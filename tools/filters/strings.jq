.contents | to_entries[] | .key as $file
| .value | to_entries[]
| select(.value | length > 20)
| "\($file | split("/") | last):\(.key | ascii_downcase) (\(.value | length)) \(.value | gsub("\n"; " ") | ltrimstr(" ") | .[:60])"
