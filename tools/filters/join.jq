# Each operation on its own, with its parameters written out: every "$ref" replaced by the definition it names.
def resolve($definitions):
  if has("$ref") then $definitions[.["$ref"] | split("/") | last] else . end;
.components.parameters as $definitions
| .paths | to_entries[] | .key as $path
| .value | to_entries[]
| {method: (.key | ascii_upcase), path: $path} + .value
| .parameters[]? |= resolve($definitions)
