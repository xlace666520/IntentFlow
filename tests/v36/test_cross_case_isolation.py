"""Case aliases and material identities never cross project boundaries."""
from tests.v36.test_case_packages_and_sandbox import local
from tests.v36.test_campus_four_rounds import create_campus


def test_campus_and_property_cannot_use_each_others_routes_or_materials(local):
    client, _ = local
    campus = create_campus(client)
    property_project = client.post('/api/projects',json={'name':'独立物业项目','mode':'property'}).json()
    campus_base = f'/api/projects/{campus["id"]}'
    assert client.get(campus_base+'/property').status_code == 400
    assert client.get(campus_base+'/case').status_code == 200
    assert client.get(f'/api/projects/{property_project["id"]}/case').json()['case']['case_id']=='property-management'
    foreign = client.get(f'/api/projects/{property_project["id"]}/case/rounds/1/materials').json()[0]
    guide = client.get(campus_base+'/learning/guide/project-context').json()
    assert foreign['id'] not in {row['id'] for row in guide['materials']}
    mine = client.get(campus_base+'/case/rounds/1/materials').json()
    assert {row['id'] for row in mine}.isdisjoint({foreign['id']})
