[.. | objects | .["$ref"] | strings]
| group_by(.) | map({ref: .[0], uses: length}) | sort_by(-.uses, .ref)[]
| "\(.uses)\t\(.ref | split("/") | last)"
