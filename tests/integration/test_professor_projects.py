def test_professor_access_across_taught_classes_and_explicit_membership(api, account_session):
    professor_id, professor = account_session("Alex Rivers", "Professor")
    _, colleague = account_session("Robin Woods", "Professor")
    _, student = account_session("Sam Fields")

    def create(path, headers, **payload):
        response = api.post(path, headers=headers, json=payload)
        assert response.status_code == 201, response.text
        return response.json()

    first, second, other = [
        create("/classes", headers, course_name=name, crn=crn, semester="Fall 2026")
        for headers, name, crn in (
            (professor, "Field Methods", "12345"),
            (professor, "Mapping", "12346"),
            (colleague, "Lab Methods", "12347"),
        )
    ]
    for course in (first, second):
        create("/classes/join", student, crn=course["crn"], semester=course["semester"])
    taught_projects = [
        create(f"/classes/{course['id']}/projects", student, name=name)
        for course, name in ((first, "River Survey"), (second, "Town Map"), (first, "Field Notes"))
    ]
    unrelated = create(f"/classes/{other['id']}/projects", colleague, name="Lab Report")
    standalone = create("/projects", professor, name="Personal Notes")
    workspace = f"/projects/{unrelated['id']}/members"

    assert api.get("/classes", headers=professor).json() == [second, first]
    assert api.get(workspace, headers=professor).status_code == 404

    def visible_ids(headers):
        response = api.get("/projects", headers=headers)
        assert response.status_code == 200
        return {project["id"] for project in response.json()}

    taught_ids = {project["id"] for project in taught_projects}
    assert visible_ids(professor) == taught_ids | {standalone["id"]}
    assert visible_ids(student) == taught_ids
    create(workspace, colleague, user_id=professor_id)
    assert visible_ids(professor) == taught_ids | {standalone["id"], unrelated["id"]}
    assert api.get(workspace, headers=professor).status_code == 200
