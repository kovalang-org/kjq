select(.type == "PushEvent" and .payload.size > 1 and .actor.login != "github-actions") | .payload.commits[].message
