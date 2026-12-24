.paths | to_entries | map(
  .key as $path
  | .value | to_entries[]
  | {method: (.key | ascii_upcase), path: $path, id: .value.operationId, tag: .value.tags[0],
     params: [.value.parameters[]? | .name // (.["$ref"] | split("/") | last)],
     codes: (.value.responses | keys)})
