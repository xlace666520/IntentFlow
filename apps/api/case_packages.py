"""Read-only case catalog and bounded upload endpoints."""
from tempfile import SpooledTemporaryFile
from typing import Annotated, Literal

from fastapi import APIRouter, Header, HTTPException, Request, Response
from starlette.concurrency import run_in_threadpool

from intentflow_core.case_adapter import ADAPTER_REGISTRY
from intentflow_core.case_packages import MAX_ARCHIVE_BYTES, CasePackageStore, is_loopback, read_directory, read_package


def install_case_packages(app, data_root, root, allow_import):
    router = APIRouter(prefix='/api')
    store = CasePackageStore(data_root)

    @router.get('/cases')
    def cases():
        builtin = [{**read_directory(root/'examples'/key).receipt(), 'source':'builtin'}
                   for key, adapter in ADAPTER_REGISTRY.items() if adapter]
        return {'cases':builtin + [{**item, 'source':'imported'} for item in store.catalog()]}

    async def zip_operation(request, operation, *args):
        if request.headers.get('content-type', '').split(';', 1)[0].strip().lower() != 'application/zip':
            raise HTTPException(415, '请上传 application/zip 格式的案例包')
        with SpooledTemporaryFile(max_size=1024 * 1024) as stream:
            total = 0
            async for chunk in request.stream():
                total += len(chunk)
                if total > MAX_ARCHIVE_BYTES:
                    raise HTTPException(413, '案例包压缩文件超过上传上限')
                await run_in_threadpool(stream.write, chunk)
            stream.seek(0)
            return await run_in_threadpool(operation, stream, *args)

    @router.post('/case-packages/validate')
    async def validate(request: Request):
        package = await zip_operation(request, read_package)
        return package.receipt()

    @router.post('/case-packages/import', status_code=201)
    async def import_package(
        request: Request, response: Response,
        x_validation_hash: Annotated[str, Header(pattern=r'^[0-9a-f]{64}$')],
        x_request_id: Annotated[str, Header(pattern=r'^[a-zA-Z0-9_-]{8,128}$')],
        x_confirmed: Annotated[Literal['true'], Header()],
    ):
        client = request.client
        server = request.scope.get('server')
        if not allow_import or not client or not server or not is_loopback(client.host) or not is_loopback(server[0]):
            raise HTTPException(403, '只有本机回环监听才开放案例包导入')
        package, created = await zip_operation(request, store.install, x_validation_hash, x_request_id)
        if not created:
            response.status_code = 200
        return package.receipt()

    app.include_router(router)
