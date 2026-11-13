"""Backend owned by the launcher's process-lifetime job."""
from pathlib import Path
import os
import sys
sys.path[:0] = [str(Path(__file__).resolve().parents[1]), str(Path(__file__).resolve().parents[1] / 'src')]
import uvicorn
from apps.api.main import app

application = app._get()
server = uvicorn.Server(uvicorn.Config(application, host='127.0.0.1',
    port=int(os.environ['INTENTFLOW_LAUNCHER_PORT']), log_level='info', timeout_graceful_shutdown=10))
application.state.launcher_shutdown = lambda: setattr(server, 'should_exit', True)
server.run()
