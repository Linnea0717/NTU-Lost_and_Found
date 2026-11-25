// ERD Template for Typst
//
// Chen-style / Elmasri–Navathe conceptual ER diagrams and relational schema
// diagrams, following the graphical conventions used in class:
//   entity → shaded rectangle, weak entity → double rectangle
//   attribute → oval, key → underlined, partial key → dashed underline,
//   multivalued → double oval, derived → dashed oval, composite → branches
//   relationship → diamond, identifying relationship → double diamond
//   total participation → double edge, cardinality → 1 / N / M / (min, max)
//   schema diagram → one row of boxes per table, underlined PK, FK arrows
//
// Built on fletcher: https://typst.app/universe/package/fletcher
// Designed to be used together with @templates/homework.

// `fletcher`, `diagram`, `node`, `edge` are re-exported for custom drawing.
#import "@preview/fletcher:0.5.8" as fletcher: diagram, node, edge
// (not bound as `rect`/`ellipse` to avoid shadowing Typst's built-ins)
#let _rect = fletcher.shapes.rect
#let _ellipse = fletcher.shapes.ellipse
#let _diamond = fletcher.shapes.diamond

// ---------------------------------------------------------------------------
// Theme
// ---------------------------------------------------------------------------
#let erd-fill = rgb("#e0e0e0")   // shading of entities / relationships
#let erd-stroke = 0.6pt          // line thickness
#let erd-double = 2.4pt          // gap of double outlines / double edges
#let erd-font = "JetBrainsMono NF" // default font of both diagrams

// Shrink `body` uniformly if it is wider than the available width.
#let _fit(body) = layout(size => {
  let w = measure(body).width
  if w > size.width { scale(size.width / w * 100%, reflow: true, body) } else { body }
})

// Cardinality labels may be given as strings ("1", "N", "(1,N)") and are
// typeset in math mode so that N and M come out italic as in the slides.
#let _card(x) = if type(x) == str { eval(x, mode: "math") } else { x }

// ---------------------------------------------------------------------------
// ER diagram: objects
// ---------------------------------------------------------------------------
// The constructors below return plain data; `erd()` lays out anything
// without an explicit position and then emits fletcher nodes and edges.
//
// Positions are grid coordinates (column, row), rows increasing downwards,
// fractions allowed. Node names are labels, e.g. `name: <emp>`.

// (pos, label) or (label) from positional args
#let _pos-label(args, who) = {
  let p = args.pos()
  if p.len() == 2 { (p.at(0), p.at(1)) }
  else if p.len() == 1 { (auto, p.at(0)) }
  else { panic(who + " expects (label) or (pos, label)") }
}
#let _key(l) = if l == none { none } else { str(l) }


// Attribute. `of:` names the owner (entity, relationship, or a composite
// attribute) and draws the connecting line. Without a position the
// attribute is fanned around its owner automatically.
//   attribute([name], of: <emp>)        attribute((1, 0), [name], of: <emp>)
#let attribute(
  name: none,
  of: none,           // owner node name, e.g. <emp>
  key: false,         // underline
  partial-key: false, // dashed underline (weak entity partial key)
  multi: false,       // double oval
  derived: false,     // dashed oval
  ..args,
) = {
  let (pos, label) = _pos-label(args, "attribute")
  (
    kind: "attribute", pos: pos, label: label, name: name, of: of,
    key: key, partial-key: partial-key, multi: multi, derived: derived,
    args: args.named(),
  )
}
#let key-attribute = attribute.with(key: true)

// Compact attribute specs (strings), e.g. attributes(<emp>, "*id", "name",
// "{phone}", "/age", "addr(postal_code, addr_str)"):
//   *name      key (underlined)          ~name   partial key (dashed underline)
//   {name}     multivalued (double oval) /name   derived (dashed oval)
//   name(a, b) composite with branches (children use the same syntax)
// Items may also be `attribute(...)` objects (their `of:` is filled in) or
// plain content.
#let _split-top(s) = {
  // split on commas outside parentheses / braces
  let parts = ()
  let depth = 0
  let cur = ""
  for c in s {
    if c in "({" { depth += 1 } else if c in ")}" { depth -= 1 }
    if c == "," and depth == 0 { parts.push(cur); cur = "" } else { cur += c }
  }
  parts.push(cur)
  parts.map(p => p.trim()).filter(p => p != "")
}
#let _parse-attr(spec, owner) = {
  let s = spec.trim()
  let (key, partial, multi, derived) = (false, false, false, false)
  let loop = true
  while loop and s.len() > 0 {
    let c = s.first()
    if c == "*" { key = true; s = s.slice(1) }
    else if c == "~" { partial = true; s = s.slice(1) }
    else if c == "/" { derived = true; s = s.slice(1) }
    else if c == "{" and s.ends-with("}") { multi = true; s = s.slice(1, -1) }
    else { loop = false }
    s = s.trim()
  }
  let children = ()
  if s.ends-with(")") and s.contains("(") {
    let i = s.position("(")
    children = _split-top(s.slice(i + 1, -1))
    s = s.slice(0, i).trim()
  }
  let name = if children.len() > 0 { label(_key(owner) + ":" + s) } else { none }
  (
    attribute(s, of: owner, name: name, key: key, partial-key: partial, multi: multi, derived: derived),
    ..children.map(c => _parse-attr(c, name)).flatten(),
  )
}
#let attributes(owner, ..items) = items.pos().map(it => {
  if type(it) == str { _parse-attr(it, owner) }
  else if type(it) == dictionary { if it.of == none { it.of = owner }; it }
  else { attribute(it, of: owner) }
}).flatten()

// Entity type (position required). `weak: true` draws the double rectangle.
// Labels are upper-cased unless `caps: false`. `attrs:` takes attribute
// specs (see `attributes` below), e.g. attrs: ("*id", "name", "{phone}").
#let entity(pos, label, name: none, weak: false, fill: erd-fill, caps: true, attrs: (), ..args) = {
  let e = (
    kind: "entity", pos: pos, label: if caps { upper(label) } else { label },
    name: name, weak: weak, fill: fill,
    args: args.named(),
  )
  if attrs.len() == 0 { e } else {
    assert(name != none, message: "entity with attrs: needs a name")
    (e, ..attributes(name, ..attrs))
  }
}
#let weak-entity = entity.with(weak: true)

// Relationship type. Without a position it is placed at the centroid of
// its participants (`between: (<a>, <b>)`, or inferred from `part`).
// `identifying: true` draws the double diamond; `fit` loosens the diamond.
// Labels are upper-cased unless `caps: false`; `attrs:` as for `entity`.
//   rel_ship([works_in], name: <works>)
//   rel_ship((1, 1), [works_in], name: <works>)
#let rel_ship(
  name: none,
  between: (),
  identifying: false,
  fill: erd-fill,
  fit: 0.8,
  caps: true,
  attrs: (),
  ..args,
) = {
  let (pos, label) = _pos-label(args, "rel_ship")
  let r = (
    kind: "relationship", pos: pos, label: if caps { upper(label) } else { label }, name: name,
    between: between, identifying: identifying, fill: fill, fit: fit,
    args: args.named(),
  )
  if attrs.len() == 0 { r } else {
    assert(name != none, message: "relationship with attrs: needs a name")
    (r, ..attributes(name, ..attrs))
  }
}
#let id_rel_ship = rel_ship.with(identifying: true)
// long-form aliases
#let relationship = rel_ship
#let identifying-rel_ship = id_rel_ship
#let identifying-relationship = id_rel_ship

// Participation of entity `ent` in relationship `rel`.
//   card:  cardinality at the middle of the edge, e.g. "1", "N", "M", "(1,N)"
//   total: double line (total participation)
//   role:  role name shown near the relationship (recursive relationships)
// Extra arguments (bend:, label-side:, ...) pass through to fletcher.
#let part(
  ent, rel,
  card: none,
  total: false,
  role: none,
  card-pos: 50%,
  role-pos: 75%,
  card-side: auto,
  role-side: auto,
  ..args,
) = (
  kind: "participate", ent: ent, rel: rel, card: card, total: total,
  role: role, card-pos: card-pos, role-pos: role-pos,
  card-side: card-side, role-side: role-side, args: args.named(),
)
#let participate = part  // long-form alias

// Plain connecting line (passes straight through to fletcher).
#let attach(a, b, ..args) = edge(a, b, ..args)

// ---------------------------------------------------------------------------
// ER diagram: layout helpers
// ---------------------------------------------------------------------------
#let _is-xy(p) = type(p) == array and p.len() == 2 and p.all(v => type(v) in (int, float))
#let _deg(from, to) = {
  let a = calc.atan2(to.at(0) - from.at(0), to.at(1) - from.at(1)).deg()
  calc.rem(a + 360, 360)
}

// Fan `n` items around `o` on an ellipse of radii (rx, ry). Candidate slots
// every 10° are scored by angular distance from the blocked directions
// (the owner's edges) plus a bonus for facing `away` (degrees, or none);
// slots are taken greedily, rejecting any that would overlap a node in
// `known` or another chosen slot. If `n` slots cannot be found the ellipse
// is enlarged and the search repeats. With `away` set, only the outward
// hemisphere is used first (growing the ellipse up to 1.7×); inward slots
// are a fallback.
#let _fan-positions(o, blocked, n, rx, ry, known, away: none, outward: 1.0) = {
  if n == 0 { return () }
  let ang-dist(a, b) = { let d = calc.rem(calc.abs(a - b), 360); calc.min(d, 360 - d) }
  let clear(p, q, w, h) = calc.abs(p.at(0) - q.at(0)) >= w or calc.abs(p.at(1) - q.at(1)) >= h
  let attempt(s, strict) = {
    let slots = ()
    for a in range(0, 360, step: 10) {
      let pt = (o.at(0) + s * rx * calc.cos(a * 1deg), o.at(1) + s * ry * calc.sin(a * 1deg))
      let edge-gap = if blocked.len() == 0 { 45 } else { calc.min(..blocked.map(b => ang-dist(a, b))) }
      if strict and (edge-gap < 25 or ang-dist(a, away) > 90) { continue }
      let score = calc.min(45, edge-gap)
      if away != none { score += outward * 45 * (1 + calc.cos((a - away) * 1deg)) / 2 }
      slots.push((pt: pt, score: score))
    }
    let picked = ()
    for c in slots.sorted(key: c => -c.score) {
      if picked.len() == n { break }
      if known.all(q => clear(c.pt, q, 1.6, 0.6)) and picked.all(q => clear(c.pt, q, 1.5, 0.55)) {
        picked.push(c.pt)
      }
    }
    picked
  }
  let best = ()
  if away != none and outward > 0 {
    let s = 1.0
    while s < 1.75 {
      let picked = attempt(s, true)
      if picked.len() == n { return picked }
      s += 0.15
    }
  }
  let s = 1.0
  while s < 2.6 {
    let picked = attempt(s, false)
    if picked.len() == n { return picked }
    if picked.len() > best.len() { best = picked }
    s += 0.15
  }
  // best effort: fill the remainder evenly
  best + range(n - best.len()).map(i => {
    let a = 360 * i / (n - best.len())
    (o.at(0) + rx * calc.cos(a * 1deg), o.at(1) + ry * calc.sin(a * 1deg))
  })
}

// ---------------------------------------------------------------------------
// ER diagram: container
// ---------------------------------------------------------------------------
// The grid is (nearly) uniform: each unit is `cell-size + spacing`, so
// positions behave like graph paper.
#let erd(
  cell-size: (3em, 3em),  // minimum size of a grid cell (column, row)
  spacing: (2em, 2em),    // gap between grid cells (column, row)
  text-size: 12pt,
  font: erd-font,
  stroke: erd-stroke,
  attr-radius: (1.5, 0.8),   // auto-placed attributes: distance from owner (x, y)
  avoid-radius: 3.2,         // auto-placed attributes keep away from nodes this close
  rel-offset: (1.8, 0.8),    // spread (x, y) of parallel relationships between the same entities
  outward: 1.0,              // how strongly auto-placed attributes face away from the diagram centre (0 = off)
  fit: true,                 // shrink to the available width if wider
  ..objects,
) = block(breakable: false, {
  set text(size: text-size)
  set text(font: font) if font != auto

  let objs = objects.pos().flatten().filter(o => o != none)
  let items = objs.filter(o => type(o) == dictionary)
  let raw = objs.filter(o => type(o) != dictionary)  // fletcher passthrough
  let ents = items.filter(o => o.kind == "entity")
  let rels = items.filter(o => o.kind == "relationship")
  let attrs = items.filter(o => o.kind == "attribute")
  let parts = items.filter(o => o.kind == "participate")

  // ---- positions by node name ----
  let P = (:)
  for e in ents {
    assert(e.pos != auto, message: "entity " + repr(e.label) + " needs a position")
    if e.name != none { P.insert(_key(e.name), e.pos) }
  }

  // ---- relationships: centroid of participants ----
  let parts-of = (:)
  for r in rels.filter(r => r.name != none) {
    parts-of.insert(_key(r.name), r.between.map(_key))
  }
  for p in parts {
    let k = _key(p.rel)
    if k in parts-of and _key(p.ent) not in parts-of.at(k) {
      parts-of.at(k).push(_key(p.ent))
    }
  }
  let placed-rels = ()
  let groups = (:)  // same participant set → spread side by side
  for (i, r) in rels.enumerate() {
    if r.pos != auto {
      if r.name != none { P.insert(_key(r.name), r.pos) }
      placed-rels.push(r)
    } else {
      assert(r.name != none, message: "relationship " + repr(r.label) + " needs a name or a position")
      let ps = parts-of.at(_key(r.name), default: ()).dedup()
      let pts = ps.filter(k => k in P and _is-xy(P.at(k))).map(k => P.at(k))
      assert(pts.len() > 0, message: "cannot place relationship " + repr(r.label) + ": no positioned participants")
      let key = ps.sorted().join(",")
      groups.insert(key, groups.at(key, default: ()) + ((i, pts),))
    }
  }
  let rel-pos = (:)
  for (_, members) in groups {
    let k = members.len()
    for (j, (i, pts)) in members.enumerate() {
      let c = pts.fold((0, 0), (a, b) => (a.at(0) + b.at(0), a.at(1) + b.at(1)))
      c = (c.at(0) / pts.len(), c.at(1) / pts.len())
      let pos = if pts.len() == 1 {
        (c.at(0) + (j - (k - 1) / 2) * 1.6, c.at(1) - 1.4)  // recursive: above
      } else {
        let (dx, dy) = (pts.at(1).at(0) - pts.at(0).at(0), pts.at(1).at(1) - pts.at(0).at(1))
        let len = calc.sqrt(dx * dx + dy * dy)
        let t = j - (k - 1) / 2
        (c.at(0) - dy / len * t * rel-offset.at(0), c.at(1) + dx / len * t * rel-offset.at(1))
      }
      rel-pos.insert(str(i), pos)
    }
  }
  // push apart auto-placed relationships that still overlap (horizontally,
  // so they stay between their participants)
  let (min-dx, min-dy) = rel-offset
  for _ in range(12) {
    let keys = rel-pos.keys()
    for i in range(keys.len()) {
      for j in range(i + 1, keys.len()) {
        let (a, b) = (rel-pos.at(keys.at(i)), rel-pos.at(keys.at(j)))
        let (dx, dy) = (b.at(0) - a.at(0), b.at(1) - a.at(1))
        if calc.abs(dx) < min-dx and calc.abs(dy) < min-dy {
          let push = (min-dx - calc.abs(dx)) / 2
          let dir = if dx >= 0 { 1 } else { -1 }
          rel-pos.at(keys.at(i)) = (a.at(0) - dir * push, a.at(1))
          rel-pos.at(keys.at(j)) = (b.at(0) + dir * push, b.at(1))
        }
      }
    }
  }
  let rels = rels.enumerate().map(((i, r)) => {
    if str(i) in rel-pos { r.pos = rel-pos.at(str(i)) }
    r
  })
  for r in rels { if r.name != none { P.insert(_key(r.name), r.pos) } }

  // ---- attributes: fan around owner in the free angular gaps ----
  let neighbours(owner) = {
    // names of nodes already connected to `owner` (block those directions)
    let out = ()
    for p in parts {
      if _key(p.ent) == owner { out.push(_key(p.rel)) }
      if _key(p.rel) == owner { out.push(_key(p.ent)) }
    }
    for a in attrs {
      if a.name != none and _key(a.name) == owner and a.of != none { out.push(_key(a.of)) }
    }
    out
  }
  // diagram centre: attributes prefer to face away from it
  let anchors = ents.map(e => e.pos).filter(_is-xy)
  let centre = if anchors.len() == 0 { none } else {
    let c = anchors.fold((0, 0), (a, b) => (a.at(0) + b.at(0), a.at(1) + b.at(1)))
    (c.at(0) / anchors.len(), c.at(1) / anchors.len())
  }
  let attrs = attrs.enumerate().map(((i, a)) => a + (idx: i))
  let done = (:)
  for a in attrs.filter(a => a.pos != auto) {
    done.insert(str(a.idx), a.pos)
    if a.name != none { P.insert(_key(a.name), a.pos) }
  }
  let pending = attrs.filter(a => a.pos == auto)
  let rounds = 0
  while pending.len() > 0 and rounds < 8 {
    rounds += 1
    let ready = pending.filter(a => a.of != none and _key(a.of) in P and _is-xy(P.at(_key(a.of))))
    assert(ready.len() > 0, message: "cannot place attributes " + repr(pending.map(a => a.label)) + ": owner missing or not positioned")
    let owners = ready.map(a => _key(a.of)).dedup()
    for owner in owners {
      let o = P.at(owner)
      let group = ready.filter(a => _key(a.of) == owner)
      let blocked = ()
      for n in neighbours(owner) {
        if n in P and _is-xy(P.at(n)) { blocked.push(_deg(o, P.at(n))) }
      }
      // anything already positioned nearby also blocks its direction
      let near = P.values() + done.values()
      for q in near.filter(q => _is-xy(q) and q != o) {
        let (dx, dy) = (q.at(0) - o.at(0), q.at(1) - o.at(1))
        if calc.sqrt(dx * dx + dy * dy) < avoid-radius { blocked.push(_deg(o, q)) }
      }
      let known = near.filter(q => _is-xy(q) and q != o)
      let away = if centre == none or outward == 0 { none } else {
        let (dx, dy) = (o.at(0) - centre.at(0), o.at(1) - centre.at(1))
        if calc.sqrt(dx * dx + dy * dy) < 0.5 { none } else { _deg(centre, o) }
      }
      let pts = _fan-positions(o, blocked, group.len(), ..attr-radius, known, away: away, outward: outward)
      for (a, pt) in group.zip(pts) {
        done.insert(str(a.idx), pt)
        if a.name != none { P.insert(_key(a.name), pt) }
      }
    }
    pending = pending.filter(a => str(a.idx) not in done)
  }
  let attrs = attrs.map(a => { a.pos = done.at(str(a.idx)); a })

  // ---- parallel participations (recursive relationships): auto bend ----
  let pair-count = (:)
  for p in parts {
    let k = _key(p.ent) + "->" + _key(p.rel)
    pair-count.insert(k, pair-count.at(k, default: 0) + 1)
  }
  let pair-seen = (:)
  let bent = ()
  for p in parts {
    let k = _key(p.ent) + "->" + _key(p.rel)
    let n = pair-count.at(k)
    if n > 1 and "bend" not in p.args {
      let j = pair-seen.at(k, default: 0)
      pair-seen.insert(k, j + 1)
      p.args.insert("bend", (j - (n - 1) / 2) * 50deg)
    }
    bent.push(p)
  }
  let parts = bent

  // ---- emit fletcher objects ----
  let nodes = ()
  for e in ents {
    nodes.push(if e.weak {
      node(
        e.pos, box(fill: e.fill, stroke: stroke, inset: 6pt, e.label),
        name: e.name, shape: _rect, fill: none, inset: 3pt, ..e.args,
      )
    } else {
      node(e.pos, e.label, name: e.name, shape: _rect, fill: e.fill, inset: 6pt, ..e.args)
    })
  }
  for r in rels {
    nodes.push(node(
      r.pos, r.label, name: r.name, shape: _diamond.with(fit: r.fit), fill: r.fill, inset: 2pt,
      extrude: if r.identifying { (erd-double, 0pt) } else { (0pt,) },
      ..r.args,
    ))
  }
  for a in attrs {
    let lbl = if a.key { underline(a.label) }
      else if a.partial-key { underline(stroke: (dash: "dashed"), a.label) }
      else { a.label }
    nodes.push(node(
      a.pos, lbl, name: a.name, shape: _ellipse, fill: none, inset: 4pt,
      extrude: if a.multi { (erd-double, 0pt) } else { (0pt,) },
      stroke: if a.derived { (dash: "dashed") } else { auto },
      ..a.args,
    ))
    if a.of != none { nodes.push(edge(auto, a.of)) }  // auto = the node just above
  }
  let edges = ()
  for p in parts {
    edges.push(edge(
      p.ent, p.rel,
      label: _card(p.card), label-pos: p.card-pos, label-side: p.card-side,
      extrude: if p.total { (-erd-double / 2, erd-double / 2) } else { (0pt,) },
      ..p.args,
    ))
    if p.role != none {
      edges.push(edge(
        p.ent, p.rel, stroke: none, label: p.role,
        label-pos: p.role-pos, label-side: p.role-side,
        bend: p.args.at("bend", default: 0deg),
      ))
    }
  }

  let dia = diagram(
    spacing: spacing,
    cell-size: cell-size,
    node-stroke: stroke,
    edge-stroke: stroke,
    node-fill: none,
    node-outset: 0pt,
    label-sep: 0.3em,
    ..nodes, ..edges, ..raw,
  )
  if fit { _fit(dia) } else { dia }
})

// ---------------------------------------------------------------------------
// Relational schema diagram
// ---------------------------------------------------------------------------

// One table (relation). Rows are stacked top to bottom in order of
// appearance unless `row:` is given; `x:` shifts the row horizontally.
//   relation("EMPLOYEE", ("id", "name", "store_id"), pk: ("id",))
// Reference columns from `fk` as "employee.id" (table id defaults to the
// lower-cased table name; override with `id:`). The table name is shown
// upper-cased unless `caps: false`.
#let relation(name, columns, pk: (), id: auto, row: auto, x: auto, caps: true) = (
  kind: "relation",
  name: if caps { upper(name) } else { name },
  id: if id == auto { lower(name) } else { id },
  columns: columns,
  pk: if type(pk) == array { pk } else { (pk,) },
  row: row,
  x: x,
)

// Foreign key arrow from column `from` to column `to` ("table.column").
// Routed automatically: exits the FK cell downwards, runs along a lane
// under the row, travels in a channel right of all tables, and enters the
// referenced PK cell from below. Pass `via:` (list of fletcher coordinates)
// to route by hand instead.
#let fk(from, to, via: auto, marks: "-|>", ..args) = (
  kind: "fk", from: from, to: to, via: via, marks: marks, args: args,
)

#let _split-ref(r) = {
  let parts = r.split(".")
  assert(parts.len() == 2, message: "column reference must be \"table.column\", got " + r)
  parts
}
// fletcher splits node names on ".", so node names use ":" instead.
#let _cell-name(t, c) = t + ":" + c

#let schema(
  text-size: 9pt,
  font: erd-font,
  stroke: erd-stroke,
  cell-inset: (x: 5pt, y: 3pt),
  row-gap: 6pt,       // minimum vertical space between rows (lanes add to it)
  lane: 9pt,          // first FK lane distance below a row (clears the arrowhead)
  lane-step: 3.5pt,   // distance between successive FK lanes
  channel-gap: 8pt,   // space between tables' right edge and the FK channel
  title-gap: 2pt,     // space between table name and its row
  fit: true,          // shrink to the available width if wider
  compact: false,     // lanes numbered per row and channels shared, instead of one global lane per FK
  table-gap: 14pt,    // horizontal space between tables placed on the same row
  ..objects,
) = block(breakable: false, {
  set text(size: text-size)
  set text(font: font) if font != auto
  context {
    let objs = objects.pos().flatten().filter(o => o != none)
    let rels = objs.filter(o => o.kind == "relation")
    let fks = objs.filter(o => o.kind == "fk")

    // --- measure ---
    let cell(c, is-pk) = box(inset: cell-inset, if is-pk { underline(c) } else { c })
    let title(n) = box(inset: (y: 1pt), text(weight: "bold", size: 0.9em, n))
    let cell-h = measure(cell("X", false)).height
    let title-h = measure(title("X")).height

    // --- assign rows ---
    let next-row = 0
    let placed = ()
    for r in rels {
      let row = if r.row == auto { next-row } else { r.row }
      next-row = row + 1
      placed.push(r + (row: row))
    }
    // horizontal placement: `x: auto` puts a table right after the previous one on its row
    let cursor = (:)
    let placed2 = ()
    for r in placed {
      let x = if r.x == auto {
        if str(r.row) in cursor { cursor.at(str(r.row)) + table-gap } else { 0pt }
      } else { r.x }
      let w = r.columns.map(c => measure(cell(c, c in r.pk)).width).sum()
      cursor.insert(str(r.row), x + w)
      placed2.push(r + (x: x))
    }
    placed = placed2
    let rels = placed
    let row-of = (:)
    for r in rels { row-of.insert(r.id, r.row) }

    // --- FK lanes: nested by global index; every lane runs under both the
    // source row and the target row, so size each row's gap accordingly ---
    let depth = (:)  // row → deepest lane below it
    let routed = ()
    for (i, f) in fks.enumerate() {
      let (ft, fc) = _split-ref(f.from)
      let (tt, tc) = _split-ref(f.to)
      assert(ft in row-of, message: "unknown table in " + f.from)
      assert(tt in row-of, message: "unknown table in " + f.to)
      let d = lane + i * lane-step
      if not compact {
        for row in (row-of.at(ft), row-of.at(tt)) {
          depth.insert(str(row), calc.max(depth.at(str(row), default: 0pt), d))
        }
      }
      routed.push(f + (d: d, ds: d, dt: d, ch: i, ft: ft, fc: fc, tt: tt, tc: tc))
    }
    let fks = routed
    if compact {
      // approximate x of a column centre, for ordering lanes under a row
      let col-x(t, c) = {
        let r = rels.find(r => r.id == t)
        let x = r.x
        for cc in r.columns {
          let w = measure(cell(cc, cc in r.pk)).width
          if cc == c { return x + w / 2 }
          x += w
        }
        x
      }
      // lanes under each row: one per FK end (a same-row FK uses one lane);
      // the end furthest right gets the shallowest lane, so drops do not cross lanes
      let ends = (:)
      for (i, f) in fks.enumerate() {
        let rs = row-of.at(f.ft)
        let rt = row-of.at(f.tt)
        let k = str(rs)
        ends.insert(k, ends.at(k, default: ()) + ((i: i, side: "s", x: col-x(f.ft, f.fc)),))
        if rt != rs {
          let k = str(rt)
          ends.insert(k, ends.at(k, default: ()) + ((i: i, side: "t", x: col-x(f.tt, f.tc)),))
        }
      }
      let ds = fks.map(f => 0pt)
      let dt = fks.map(f => 0pt)
      for (k, es) in ends {
        let sorted = es.sorted(key: e => -e.x.pt())
        for (j, e) in sorted.enumerate() {
          let d = lane + j * lane-step
          if e.side == "s" { ds.at(e.i) = d } else { dt.at(e.i) = d }
          depth.insert(k, calc.max(depth.at(k, default: 0pt), d))
        }
      }
      // channels: FKs whose row spans overlap need different channels
      let span(f) = {
        let a = row-of.at(f.ft)
        let b = row-of.at(f.tt)
        (calc.min(a, b), calc.max(a, b))
      }
      let order = range(fks.len()).sorted(key: i => (span(fks.at(i)).at(0), -span(fks.at(i)).at(1)))
      let ch = fks.map(f => 0)
      let used = ()  // (channel, lo, hi)
      for i in order {
        let (lo, hi) = span(fks.at(i))
        if lo == hi { continue }
        let c = 0
        while used.any(u => u.at(0) == c and not (u.at(2) < lo or hi < u.at(1))) { c += 1 }
        ch.at(i) = c
        used.push((c, lo, hi))
      }
      fks = fks.enumerate().map(((i, f)) => {
        let dd = if row-of.at(f.ft) == row-of.at(f.tt) { ds.at(i) } else { dt.at(i) }
        f + (ds: ds.at(i), dt: dd, ch: ch.at(i))
      })
    }

    // --- row y positions (y grows upwards) ---
    let rows = rels.map(r => r.row).dedup().sorted()
    let row-y = (:)
    let y = 0pt
    for row in rows {
      row-y.insert(str(row), y)
      y -= cell-h + depth.at(str(row), default: 0pt) + row-gap + title-h + title-gap
    }

    // --- layout tables ---
    let nodes = ()
    let cols = (:)  // "table:col" → (x, y)
    let right-edge = 0pt
    for r in rels {
      let y = row-y.at(str(r.row))
      let x = r.x
      for c in r.columns {
        let content = cell(c, c in r.pk)
        let w = measure(content).width
        nodes.push(node(
          (x + w / 2, y), content,
          name: label(_cell-name(r.id, c)),
          shape: _rect, inset: 0pt, stroke: stroke, fill: none,
        ))
        cols.insert(_cell-name(r.id, c), (x: x + w / 2, y: y, w: w))
        x += w
      }
      let t = title(r.name)
      let tw = measure(t).width
      nodes.push(node(
        (r.x + tw / 2, y + cell-h / 2 + title-gap + title-h / 2),
        t, stroke: none, inset: 0pt, fill: none,
      ))
      right-edge = calc.max(right-edge, x)
    }

    // --- route foreign keys ---
    // If a cell both receives arrows and sends out a line, the incoming
    // arrows meet in the left part of the cell and the outgoing line leaves
    // from the right part, so the two never share a vertical segment.
    // Otherwise lines enter / leave at the centre (several incoming arrows
    // still meet at one arrowhead).
    let has-in = (:)
    let has-out = (:)
    for f in fks {
      has-out.insert(_cell-name(f.ft, f.fc), true)
      has-in.insert(_cell-name(f.tt, f.tc), true)
    }
    let edges = ()
    for f in fks {
      let sn = _cell-name(f.ft, f.fc)
      let tn = _cell-name(f.tt, f.tc)
      assert(sn in cols, message: "unknown column " + f.from)
      assert(tn in cols, message: "unknown column " + f.to)
      let src = cols.at(sn)
      let dst = cols.at(tn)
      let sx = if has-in.at(sn, default: false) { src.x + src.w * 0.25 } else { src.x }
      let dx = if has-out.at(tn, default: false) { dst.x - dst.w * 0.2 } else { dst.x }
      let start = (sx, src.y - cell-h / 2)
      let end = (dx, dst.y - cell-h / 2)
      let ly-src = src.y - cell-h / 2 - f.ds
      let ly-dst = dst.y - cell-h / 2 - f.dt
      let path = if f.via != auto {
        (start, ..f.via, end)
      } else if src.y == dst.y {
        // same row: U-turn under the row
        (start, (sx, ly-src), (dx, ly-src), end)
      } else {
        let cx = right-edge + channel-gap + if compact { f.ch * lane-step } else { f.d }
        (start, (sx, ly-src), (cx, ly-src), (cx, ly-dst), (dx, ly-dst), end)
      }
      edges.push(edge(vertices: path, f.marks, stroke: stroke, corner-radius: 0pt, mark-scale: 140%, ..f.args))
    }

    let dia = diagram(node-stroke: stroke, edge-stroke: stroke, ..nodes, ..edges)
    if fit { _fit(dia) } else { dia }
  }
})
