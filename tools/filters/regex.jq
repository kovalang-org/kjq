select(.type == "PushEvent") | .payload.commits[]
| select(.message | test("fix(es|ed)?|bug"; "i"))
| [.sha[:8], (.message | capture("(?<word>[a-z]+) +#(?<issue>[0-9]+)"; "i") | .word, .issue)] | @csv
