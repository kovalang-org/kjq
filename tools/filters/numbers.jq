# The bounding box and the outline's length, in thousandths of a degree, of each area.
.features[]
| .properties.recnum as $id
| [.geometry | if .type == "Polygon" then .coordinates else .coordinates[] end] as $rings
| (reduce $rings[][][] as [$x, $y] ([180, 90, -180, -90];
    [([.[0], $x] | min), ([.[1], $y] | min), ([.[2], $x] | max), ([.[3], $y] | max)])) as $box
| ([$rings[][] | foreach .[] as [$x, $y] ({}; {x: $x, y: $y, step: (if .x then (($x - .x) * ($x - .x) + ($y - .y) * ($y - .y)) | sqrt else 0 end)}; .step)]
   | add) as $length
| [$id, $box, ($length * 1000 | round)]
