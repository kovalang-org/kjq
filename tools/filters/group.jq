group_by(.repo.name)
| map({repo: .[0].repo.name, events: length, actors: (map(.actor.login) | unique | length), types: (map(.type) | unique)})
| sort_by(-.events, .repo)
| .[:100]
