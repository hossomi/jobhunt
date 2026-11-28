// Resume template. Inputs (sys.inputs): data (working copy YAML), strings (language strings YAML),
// lang (ISO 639-1), phone, email, url (contact info, optional).
#let data = yaml(bytes(sys.inputs.data))
#let s = yaml(bytes(sys.inputs.locale))
#let input(key) = sys.inputs.at(key, default: "")

#let fmt-date(d) = {
  if d == none or d == "" { return s.present }
  let p = str(d).split("-")
  if p.len() == 1 { return p.at(0) }
  let month = s.months.at(int(p.at(1)) - 1)
  if p.len() == 2 { month + " " + p.at(0) } else { str(int(p.at(2))) + " " + month + " " + p.at(0) }
}
#let period(item) = {
  let start = item.at("startDate", default: none)
  let end = item.at("endDate", default: none)
  if start == none { fmt-date(end) } else { fmt-date(start) + " - " + fmt-date(end) }
}
#let bare-url(u) = u.replace(regex("^https?://(www\.)?"), "").trim("/", at: end)

#set document(title: data.basics.name, author: data.basics.name)
#set page(paper: "a4", margin: (x: 16mm, y: 15mm))
#set text(font: ("Arial", "Helvetica", "Liberation Sans", "DejaVu Sans"), size: 10pt, lang: s.name)
#set par(leading: 0.45em, spacing: 0.7em)
#set list(indent: 0.4em, spacing: 0.5em)
#show heading.where(level: 2): it => {
  v(0.6em)
  text(size: 11.5pt, weight: "bold", upper(it.body))
  v(-0.5em)
  line(length: 100%, stroke: 0.5pt)
}

#align(center)[
  #text(size: 20pt, weight: "bold", data.basics.name) \
  #text(size: 12pt, data.basics.at("label", default: "")) \
  #{
    let profiles = data.basics.at("profiles", default: ())
    let items = (input("phone"), input("email"), input("url")).filter(x => x != "")
    items += profiles.map(p => link(p.url, bare-url(p.url)))
    items.join(" | ")
  }
]

#let summary = data.at("summary", default: ())
#if summary.len() > 0 [
  == #s.headings.summary
  #for sentence in summary [- #sentence]
]

#let skills = data.at("skills", default: ())
#if skills.len() > 0 [
  == #s.headings.skills
  #skills.join(", ")
]

#let work = data.at("work", default: ())
#if work.len() > 0 [
  == #s.headings.work
  #for job in work {
    block(breakable: false, above: 0.9em)[
      #let name = if "url" in job { link(job.url, job.name) } else { job.name }
      *#name* #h(1fr) #job.at("location", default: "") \
      #emph(job.position) #h(1fr) #emph(period(job))
      #for h in job.at("highlights", default: ()) [- #h]
    ]
  }
]

#let education = data.at("education", default: ())
#if education.len() > 0 [
  == #s.headings.education
  #for e in education [
    - *#e.institution* #if "startDate" in e or "endDate" in e [(#emph(period(e)))]
  ]
]

#let languages = data.at("languages", default: ())
#if languages.len() > 0 [
  == #s.headings.languages
  #for l in languages [- *#l.language*: #l.fluency]
]

#context [#metadata(counter(page).final().first()) <page-count>]
