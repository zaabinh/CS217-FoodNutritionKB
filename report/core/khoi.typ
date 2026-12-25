// =============================================================
//  core/khoi.typ — Khối dùng chung cho các chương:
//  bảng, thuật toán, hộp ví dụ và sơ đồ vẽ bằng Typst thuần
// =============================================================
#let navy = rgb("#1e3a5f")
#let nen-xanh = rgb("#e8f0fb")
#let nen-la = rgb("#e6f5ea")
#let nen-vang = rgb("#fdf3d3")
#let nen-do = rgb("#fbe6e6")
#let nen-xam = rgb("#f1f5f9")

// Bảng có chú thích; ô viết trong ngoặc vuông như bảng Typst thường
#let bang(cols, al, head, ..cells, cap: none, size: 10pt) = figure(
  kind: table, supplement: [Bảng], caption: cap,
  {
    set par(justify: false, first-line-indent: 0pt, leading: 0.55em)
    set text(size: size)
    table(
      columns: cols, align: al, inset: (x: 5pt, y: 4.5pt), stroke: 0.5pt + rgb("#94a3b8"),
      fill: (_, y) => if y == 0 { nen-xanh },
      table.header(..head.map(h => [*#h*])),
      ..cells,
    )
  },
)

// Hình ảnh có sẵn
#let hinh(path, width: 100%, cap: none, vien: false) = figure(
  kind: image, supplement: [Hình], caption: cap,
  if vien { box(stroke: 0.6pt + rgb("#94a3b8"), radius: 3pt, clip: true, image("../assets/figures/" + path, width: width)) } else { image("../assets/figures/" + path, width: width) },
)

// Thuật toán: mỗi dòng là (mức thụt, nội dung)
#let thuat-toan(ten, vao, ra, ..dong) = {
  let ds = dong.pos()
  figure(kind: "algorithm", supplement: [Thuật toán], caption: none, numbering: "1", block(
    width: 100%, stroke: (top: 1.2pt + navy, bottom: 1.2pt + navy), inset: (x: 6pt, y: 7pt), breakable: false, {
      set par(justify: false, first-line-indent: 0pt, leading: 0.6em)
      set text(size: 11pt)
      set align(left)
      context [*Thuật toán #counter(figure.where(kind: "algorithm")).display().* #ten]
      line(length: 100%, stroke: 0.5pt + navy)
      [*Vào:* #vao \ *Ra:* #ra]
      v(2pt)
      grid(columns: (1.6em, 1fr), row-gutter: 0.62em, align: (right, left), column-gutter: 0.7em,
        ..ds.enumerate().map(((i, d)) => (text(size: 9pt, fill: luma(110))[#(i + 1)], pad(left: d.at(0) * 1.4em, d.at(1)))).flatten())
    }))
}

// Hộp ví dụ / nhận xét
#let hop(tieu-de, than, mau: nen-xam) = block(width: 100%, fill: mau, stroke: (left: 2.5pt + navy), inset: 9pt, radius: 2pt, breakable: false, above: 1.1em, below: 1.1em, {
  set par(first-line-indent: 0pt)
  [*#tieu-de* ]
  than
})

// Mã nguồn, kết quả dòng lệnh
#let ma(than, size: 8.5pt) = block(width: 100%, fill: nen-xam, inset: 8pt, radius: 3pt, breakable: true, above: 1em, below: 1em, {
  set par(justify: false, first-line-indent: 0pt, leading: 0.5em)
  show raw: set text(size: size)
  than
})

// ----- sơ đồ: tọa độ tính bằng cm, gốc ở góc trên trái -------------------------------
#let khung(w, h, than, cap: none) = figure(kind: image, supplement: [Hình], caption: cap, block(width: w * 1cm, height: h * 1cm, breakable: false, {
  set par(justify: false, first-line-indent: 0pt, leading: 0.42em)
  set align(left)
  than
}))
#let o(x, y, w, h, ten, phu: none, nen: white, net: "solid", co: 10pt) = place(top + left, dx: x * 1cm, dy: y * 1cm,
  rect(width: w * 1cm, height: h * 1cm, radius: 4pt, fill: nen, inset: 3pt, stroke: (paint: navy, thickness: 0.9pt, dash: net),
    align(center + horizon, { set text(size: co); strong(ten); if phu != none { linebreak(); text(size: co - 1.5pt, fill: luma(70), phu) } })))
#let ten(points, net: "solid", mau: navy) = {
  for i in range(points.len() - 1) {
    let (a, b) = (points.at(i), points.at(i + 1))
    place(top + left, line(start: (a.at(0) * 1cm, a.at(1) * 1cm), end: (b.at(0) * 1cm, b.at(1) * 1cm), stroke: (paint: mau, thickness: 0.9pt, dash: net)))
  }
  let (a, b) = (points.at(-2), points.at(-1))
  let g = calc.atan2(b.at(0) - a.at(0), b.at(1) - a.at(1))
  let p(d, s) = ((b.at(0) - 0.2 * calc.cos(g + d)) * 1cm, (b.at(1) - 0.2 * calc.sin(g + d)) * 1cm)
  place(top + left, polygon(fill: mau, stroke: none, (b.at(0) * 1cm, b.at(1) * 1cm), p(24deg, 1), p(-24deg, 1)))
}
#let chu(x, y, than, w: 3, co: 8.5pt, al: center) = place(top + left, dx: x * 1cm, dy: y * 1cm, block(width: w * 1cm, align(al, text(size: co, fill: luma(50), than))))
