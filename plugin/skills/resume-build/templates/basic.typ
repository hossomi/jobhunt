// General resume template. Inputs (sys.inputs), each as YAML text or as <name>-path, a YAML file path
// (relative to this file, or to the project root if it starts with "/"):
//    data: resume data
//    config: template configuration
//    locale: strings for current locale
// ==================================================

#let input(name) = if name in sys.inputs {
  bytes(sys.inputs.at(name))
} else if name + "-path" in sys.inputs {
  read(sys.inputs.at(name + "-path"), encoding: none)
} else {
  panic("Missing input: " + name + " or " + name + "-path")
}
#let data = yaml(input("data"))
#let locale = yaml(input("locale"))
#let config = yaml(input("config"))

#let format-date(date-str) = {
  if date-str == none or date-str == "" { return locale.present }

  let date-tokens = str(date-str).split("-")
  let year = int(date-tokens.at(0, default: 0))
  let month = int(date-tokens.at(1, default: 0))
  let day = int(date-tokens.at(2, default: 0))
  let month-short = if month > 0 { locale.months.at(month - 1) } else { none }

  // Year only
  if month == 0 { return str(year) }
  // Year-month
  if day == 0 { return month-short + " " + str(year) }
  // Year-month-day
  return str(day) + " " + month-short + " " + str(year)
}

#let format-period(start, end) = {
  if start == none { format-date(end) } else { format-date(start) + " - " + format-date(end) }
}

#let format-location(loc) = {
  if loc == none { return "" }
  if type(loc) == str { return loc }
  let place = ("city", "region", "countryCode").map(k => loc.at(k, default: "")).filter(x => x != "")
  let parts = (loc.at("address", default: ""), place.join(", ")).filter(x => x != "" and x != none)
  if parts.len() == 0 { "" } else { parts.join(" - ") }
}

#let format-url(url) = {
  ("https://", "http://", "www.")
    .fold(url, (current-url, prefix) => current-url.trim(prefix, at: start, repeat: false))
    .trim("/", at: end)
}

// ==================================================
// Document setup
// ==================================================

#set document(title: data.basics.name, author: data.basics.name)
#set page(paper: "a4", margin: (x: 16mm, y: 15mm))
#set text(font: "Arial", size: 10pt, lang: locale.code)
#set par(leading: 0.45em, spacing: 0.7em)
#set list(indent: 0.4em, spacing: 0.5em)

// ==================================================
// Style
// ==================================================

#show heading.where(level: 1): it => block(below: 0.7em, {
  text(size: 20pt, weight: "bold", it.body)
})

#show heading.where(level: 2): it => block(above: 1.4em, below: 0.7em, {
  text(size: 12pt, weight: "bold", upper(it.body))
  v(-0.5em)
  line(length: 100%, stroke: 0.5pt)
})

#show label("subtitle"): it => block(above: 1.4em, below: 0.7em, {
  text(size: 12pt, it)
})

#show label("section"): it => block(above: 1.4em, below: 0.7em, {
  text(size: 10pt, it)
})

// ==================================================
// Document
// ==================================================

// Header
#align(center)[
  = #data.basics.name
  #text(data.basics.at("label", default: "")) #label("subtitle")
  #{
    let profiles = data.basics.at("profiles", default: ()).map(profile => format-url(profile.url))
    let contacts = ("phone", "email", "url").filter(it => it in data.basics).map(it => data.basics.at(it))

    (contacts + profiles).join(" | ")
  } #label("section")
]

// Summary
#let summary = data.basics.at("summary", default: none)
#if summary != none [
  == #locale.headings.summary
  #summary.split("\n").map(it => [- #it]).join()
] #label("section")

// Map skill levels to their numeric ranking (highest level first).
#let skill-levels = (
  locale
    .at("skill-levels")
    .enumerate()
    .fold((:), (levels, (i, l)) => {
      levels.insert(l, i)
      return levels
    })
)

// Flatten skills to their keywords ordered by skill level (highest first).
#let skills = (
  data
    .at("skills", default: ())
    .fold((:), (skills, s) => {
      if not (s.name in skills) {
        skills.insert(s.name, skill-levels.values().map(_ => ()))
      }
      let level = skill-levels.at(s.level)
      skills.at(s.name).at(level) += s.keywords
      return skills
    })
)

// Skills
#if skills.len() > 0 [
  == #locale.headings.skills
  #context {
    let labels = skills.keys().map(name => [*#name:*~])
    let width = calc.max(..labels.map(label => measure(label).width))
    for (keywords, label) in skills.values().zip(labels) {
      par(hanging-indent: width)[
        #box(width: width, label)#keywords.flatten().join(", ")
      ]
    }
  }
]

// Work experience
#let jobs = data.at("work", default: ())
#if jobs.len() > 0 [
  == #locale.headings.work
  #for j in jobs {
    block(breakable: false, below: 1.4em)[
      === #(j.name) #h(1fr) #format-location(j.at("location", default: none)) \
      _#j.position #h(1fr) #format-period(j.startDate, j.at("endDate", default: none))_

      #{
        j.at("highlights", default: ()).map(h => [- #h]).join()
      }
    ]
  }
]

// Education
#let education = data.at("education", default: ())
#if education.len() > 0 [
  == #locale.headings.education
  #for e in education {
    let specification = ("studyType", "area").filter(it => it in e).map(it => e.at(it)).join(", ")
    [
      - *#e.institution* #if specification != none { "- " + specification } _(#format-period(e.startDate, e.at("endDate", default: none)))_
    ]
  }
]

// Certificates
#let certificates = data.at("certificates", default: ())
#if certificates.len() > 0 [
  == #locale.headings.certificates
  #for c in certificates [
    - *#c.name* - #c.issuer #if "date" in c [ _(#format-date(c.date))_]
  ]
]

// Publications
#let publications = data.at("publications", default: ())
#if config.at("include_publications", default: false) and publications.len() > 0 [
  == #locale.headings.publications
  #for p in publications [
    - #p.name. _#(p.publisher) #if "releaseDate" in p [ (#p.releaseDate.split("-").at(0)) ]_
  ]
]

// Languages
#let l = data.at("languages", default: ())
#if l.len() > 0 [
  == #locale.headings.languages
  #for language in l [- *#language.language* - #language.fluency]
]
