walk(if type == "object" then with_entries(select(.key != "description" and .key != "example" and .key != "examples")) else . end)
