graph [
  directed 1
  label "a < b &#38; &#34;c&#34;"
  node [
    id 0
    label "start&#10;JMP \x"
    kind "entry"
    key "1001d50"
  ]
  node [
    id 1
    label "f<int>"
    kind "function"
    color "#1e90ff"
  ]
  node [
    id 2
    label "+"
    kind "ir-operation"
    key "2:1f"
  ]
  node [
    id 3
    label ""
    kind "root"
  ]
  edge [
    source 0
    target 1
    label ""
    kind "fall-through"
  ]
  edge [
    source 0
    target 2
    label "if a&#38;b"
    kind "branch"
    key "7"
  ]
  edge [
    source 1
    target 3
    label ""
    kind "read"
    color "#010203"
  ]
  edge [
    source 2
    target 2
    label ""
    kind "jump"
  ]
]
