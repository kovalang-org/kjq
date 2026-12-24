{id, payload: (.payload | tojson), repo: .repo.name} | .size = (.payload | fromjson | length) | tojson
