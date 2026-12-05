// Shared helpers for hw3_zh.typ
// (paths in this file are relative to the assets/ folder)

// font used in schema / FD diagrams (bundled with Typst, so it compiles everywhere)
#let diag-font = "DejaVu Sans Mono"

// booktabs-style horizontal rules
#let toprule = table.hline(stroke: 0.8pt)
#let midrule = table.hline(stroke: 0.4pt)

// A data table: header cells in monospace (column names), body in monospace too
// r = (header: (...), rows: ((...), ...))
#let rtable(r, size: 9pt, inset-x: 8pt, mono-body: true) = {
  set text(size: size)
  set par(justify: false, first-line-indent: 0pt)
  // 小表格不跨頁，避免表頭和內容被拆到兩頁
  block(breakable: false, table(
    columns: r.header.len(),
    stroke: none,
    align: center + horizon,
    inset: (x: inset-x, y: 3.2pt),
    toprule,
    ..r.header.map(h => raw(h)),
    midrule,
    ..r.rows.flatten().map(c => if mono-body and type(c) == str { raw(c) } else { [#c] }),
    toprule,
  ))
}

// Source code read from assets/code/, so the report shows exactly the code we ran
#let code(name) = {
  let body = raw(read("code/" + name), lang: "sql", block: true)
  block(breakable: false, body)
}

#let js-code(name) = {
  let body = raw(read("code/" + name), lang: "js", block: true)
  block(breakable: false, body)
}

// Bold sub-problem label, e.g. (a)
#let sub(label) = block(above: 1.3em, below: 0.7em, sticky: true, text(weight: "bold", label))

// Shrink `body` uniformly if it is wider than the available width
#let fit-width(body) = layout(size => {
  let w = measure(body).width
  if w > size.width { scale(size.width / w * 100%, reflow: true, body) } else { body }
})

// ---------------------------------------------------------------------------
// Functional-dependency diagram in the style of the lecture slides
// (DB2-03 Normalization): a relation drawn as one row of boxes, PK underlined,
// each dependency drawn below it with a label (FD1, FD2, ...) on the left:
// vertical ticks from the LHS columns, a horizontal line, and arrows up to
// the RHS columns. An MVD is drawn dashed with a double arrowhead (↠).
//
//   fdrel("CONSULTING", ("engineer_id", "customer_id", "fee"),
//     pk: ("engineer_id", "customer_id"),
//     fds: ((label: "FD1", lhs: ("engineer_id", "customer_id"), rhs: ("fee",)),))
// ---------------------------------------------------------------------------
#let fdrel(
  name, cols,
  pk: (),
  fds: (),
  size: 8pt,
  gap: 11pt,       // vertical distance between successive FD lines
  label-w: 30pt,   // room on the left for the FD labels
  stroke: 0.6pt,
) = context {
  set text(size: size, font: diag-font)
  set par(justify: false, first-line-indent: 0pt)
  let inset = (x: 5pt, y: 3.2pt)
  let cell(c) = box(inset: inset, if c in pk { underline(c) } else { c })
  let widths = cols.map(c => measure(cell(c)).width)
  let cell-h = measure(cell("Xg")).height
  let title = text(weight: "bold", size: 0.95em, upper(name))
  let title-h = measure(title).height + 3pt
  let xs = ()
  let acc = label-w
  for w in widths { xs.push(acc + w / 2); acc += w }
  let total-w = calc.max(acc, label-w + measure(title).width)
  let bottom = title-h + cell-h
  let total-h = bottom + fds.len() * gap + 4pt

  let idx(c) = {
    let i = cols.position(x => x == c)
    assert(i != none, message: "unknown column " + c + " in " + name)
    i
  }
  // a column that is both an LHS (of some dependency) and an RHS (of
  // another) gets its arrowheads in the left part of the cell and its LHS
  // line from the right part, so the two never overlap (as in the slides);
  // otherwise lines meet the cell at its centre
  let used-l = fds.map(fd => fd.lhs).flatten()
  let used-r = fds.map(fd => fd.rhs).flatten()
  let both(c) = c in used-l and c in used-r
  let in-x(c) = { let i = idx(c); if both(c) { xs.at(i) - widths.at(i) * 0.2 } else { xs.at(i) } }
  let out-x(c) = { let i = idx(c); if both(c) { xs.at(i) + widths.at(i) * 0.22 } else { xs.at(i) } }
  let head(x, y) = polygon(fill: black, stroke: none, (x, y), (x - 2.1pt, y + 4.4pt), (x + 2.1pt, y + 4.4pt))

  box(width: total-w, height: total-h, {
    place(top + left, dx: label-w, title)
    place(top + left, dx: label-w, dy: title-h,
      stack(dir: ltr, ..cols.map(c => box(stroke: stroke, cell(c)))))
    for (i, fd) in fds.enumerate() {
      let mvd = fd.at("mvd", default: false)
      let st = if mvd { (paint: black, thickness: stroke, dash: (2.2pt, 1.6pt)) } else { stroke }
      let y = bottom + (i + 1) * gap
      let lx = fd.lhs.map(c => out-x(c))
      let rx = fd.rhs.map(c => in-x(c))
      let all = lx + rx
      let (x0, x1) = (calc.min(..all), calc.max(..all))
      place(top + left, dx: 0pt, dy: y - 0.55em, text(size: 0.9em, fd.label))
      place(top + left, line(start: (x0, y), end: (x1, y), stroke: st))
      for x in lx {
        place(top + left, line(start: (x, bottom), end: (x, y), stroke: st))
      }
      for x in rx {
        place(top + left, line(start: (x, bottom + 4pt), end: (x, y), stroke: st))
        place(top + left, head(x, bottom))
        if mvd { place(top + left, head(x, bottom + 3.4pt)) }
      }
    }
  })
}

// several FD diagrams laid out in a row; if the row is wider than the page,
// they are stacked vertically instead (each one shrunk only if necessary)
#let fdrow(..rels, gap: 22pt, vgap: 8pt) = layout(size => {
  let rs = rels.pos()
  let row = stack(dir: ltr, spacing: gap, ..rs)
  if measure(row).width <= size.width { row } else {
    box(align(left, stack(dir: ttb, spacing: vgap, ..rs.map(r => fit-width(r)))))
  }
})

// arrows used in the text for FDs and MVDs (typeset in math so that the
// glyphs come from the math font on every machine)
#let fdarrow = $arrow.r$
#let mvdarrow = $arrow.r.twohead$

// allow long inline code (e.g. relation names) to break after "_"
#let breakable-raw(it) = {
  let t = it.text
  if it.block or t.len() < 8 or not t.contains("_") { it } else {
    text(font: "DejaVu Sans Mono", t.replace("_", "_" + sym.zws))
  }
}
