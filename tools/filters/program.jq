# The shape of a stream of records: how often each path occurs and with which types, as a JSON-schema guesser starts.
def kind: if type == "number" then (if floor == . then "integer" else "number" end) else type end;
def bump($k): .[$k] = (.[$k] // 0) + 1;
def shape($prefix):
  if type == "object" then
    (to_entries[] | .key as $k | .value | shape($prefix + "." + $k))
  elif type == "array" then
    (.[] | shape($prefix + "[]"))
  else [$prefix, kind] end;
def pad($n): . + (" " * ($n - length) // "");
reduce (inputs | shape("")) as [$path, $kind] ({}; .[$path] = (.[$path] // {} | bump($kind)))
| to_entries | sort_by(.key)[]
| (.key | pad(60)) + ([.value | to_entries | sort_by(.key)[] | "\(.key)=\(.value)"] | join(" "))
