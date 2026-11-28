# Resume content rules

## Behavior

- NON-NEGOTIABLE: MUST NOT fabricate experience, skills, dates, metrics, professional goal, education, certifications, publications or projects. Use only what the profile states or the user answers. If a skill, date or metric would help, ASK.
- AVOID rewording the profile unnecessarily. Only fix obvious typos and formatting.
- IGNORE soft skills. Only hard skills matter.
- IGNORE baseline skills: those expected of any professional of the area (e.g. Git and Agile for any developer, HTML for any web developer, software architecture and E2E testing for any senior developer).
- MUST NOT translate terms used as-is in the target language's tech industry (e.g. Portuguese uses "deployment pipeline", not "esteira de implantação").
- Collect all questions and ask them one by one, interview style, with suggested options.

## Writing style

- PREFER `~x` over "about x" and `x+` over "over/more than x", unless the notation is already used too often in the same sentence. Same in other languages (e.g. Portuguese `~x` over "cerca de x", `x+` over "mais de x").
- Portuguese: AVOID definite articles before proper or platform names (e.g. "migrei para AWS", not "migrei para a AWS"), unless the name is the subject of the sentence.
- Keep sentences short and scannable.

## Levels

| Language   | Skill levels (high to low)            | Language levels (high to low)                         |
| ---------- | ------------------------------------- | ----------------------------------------------------- |
| English    | `Advanced`, `Proficient`, `Practical` | `Native`, `Fluent`, `Professional`, `Conversational`  |
| Portuguese | `Avançado`, `Proficiente`, `Prático`  | `Nativo`, `Fluente`, `Profissional`, `Conversacional` |
| Other      | ASK the user                          | ASK the user                                          |

## The XYZ method

Every item that expresses competence (work highlights, achievements) MUST follow:

> [Action verb] + [what] + [how] + [measurable outcome]
>
> Set up new paid media campaigns for Latin America using Google Ads and Meta Ads that increased sales by 80% while reducing CPA by 15%.

The outcome MUST be measurable, never vague ("improving performance", "enabling growth"), and MUST be backed by the profile. A well-backed relative value beats an inaccurate direct result. In order of preference:

| Outcome               | When to use                                         | Example                                                                                                   |
| --------------------- | --------------------------------------------------- | --------------------------------------------------------------------------------------------------------- |
| Direct result         | A concrete metric was provided.                     | ...that increased sales by 80% while reducing CPA by 15%                                                  |
| Indirect contribution | The candidate contributed to a bigger outcome.      | Developed a design system used on a new product that earned $10M in revenue in its first 3 months         |
| Social proof          | The candidate contributed to well-known agents.     | Launched 3 websites using React and Node.js for Coca-Cola brands: Sprite, Schweppes and Fanta             |
| Relative value        | The candidate contributed to not well-known agents. | Implemented product discovery for a learning program at USP, one of the top 100 universities in the world |

If an item fits none, in this order:
1. ASK the user for a ballpark value, suggesting a typical interval.
2. ASK for involved agents (clients, companies, stakeholders). Search the web for their scale to use as social proof or relative value. ASK the user to confirm.
3. Estimate without inflating. ASK the user to confirm.

If an item gets long, split it into 2 short sentences (e.g. what + how, then the outcome):

> Migrated 100+ CI/CD pipelines from Azure DevOps to GitHub Actions using shared workflows and Python scripts. Reduced pipelines by almost half and pipeline code by ~75%.

## Resume YAML

Resume YAML files use the [JSON Resume](https://jsonresume.org/schema) structure and field names (never translated). They are not sent to anyone: they hold all profile information in a resume-friendly form and are the source of the PDFs.

- MUST NOT contain contact info (phone, email, personal website).
- Lists sorted newest first when they have dates, otherwise by relevance for a general-purpose resume.
- Dates as quoted strings: `"YYYY-MM-DD"`, `"YYYY-MM"` or `"YYYY"`. Omit `endDate` for current positions.
- `basics.label`: the candidate's title.
- `basics.profiles`: public online profiles (e.g. GitHub, LinkedIn).
- `basics.summary`: 3 sentences:
  1. Who the candidate is: current role + major area of work + years of experience + main skills.
  2. A measurable feat: industry, scale or well-known company + measurable outcome.
  3. Notable social proof: well-known company or award. MAY be skipped if the profile has none.
- `objective`: the candidate's professional goal.
- `work[].name`: outsourcing experiences (two company names, e.g. `Employer: Client` or `Employer - Client`) MUST be `{Employer} - {Client}`. The candidate is a full-time employee of the employer working for the client, NEVER contract work.
- `work[].location`: object with `city` (if known), `region` and `countryCode`. Remote experiences set `address: Remote` (translated).
- `work[].description`: 1-2 sentences on the company's field, highlighting its scale, notable metrics or services.
- `work[].summary`: 1-3 short sentences on the candidate's activities.
- `work[].highlights`: 1-2 short sentences each, in the [XYZ format](#the-xyz-method).
- `work[].keywords`: subset of the skills keywords, most relevant first.
- `skills`:
  - Derived from work experience, activities, summaries, projects and certifications.
  - Names and keywords are commonly searched words (prefer `DevOps` over `Infrastructure & Automation`).
  - Keywords are concrete hard skills as they appear in job postings: a named technology, tool, protocol, platform or certification (e.g. `Apache Kafka`, `Terraform`, `OPC UA`). NOT activities or practices (`Monolith to microservices migration`), umbrella concepts (`Distributed systems`) or business domains (`Renewable energy`).
  - Test each one: "Would a recruiter type this exact term into a search box?" If unsure, ASK.
  - Categorized by subarea (Backend, Frontend, Data, DevOps, Cloud, Observability...), NOT by technology type (Languages, Frameworks...).
  - `level` derived from experience: low for skills used punctually or only migrated away from; high for skills used consistently for years, in notable accomplishments or across experiences. A subarea MAY be split across levels.

## PDF resumes

PDFs are sent to recruiters and application forms. They hold the most relevant points of the resume YAML, not all of it.

- At most 2 pages. Otherwise drop the oldest work experiences and WARN the user.
- An experience is never split across pages (the template keeps each one together).
- Max 5 highlights per experience, sorted by relevance. MUST NOT drop highlights while they fit, unless they ONLY reference low-level or baseline skills. MUST keep leadership and mentoring highlights (leading, planning, training, presenting). When forced to drop, drop the least relevant non-leadership ones first.
- All languages have the same content: same skills, highlights and order. Only the language changes.
- Single column text only. NO emojis, icons, graphics or gauges (ATS-friendly).
- General-purpose: PREFER the information most relevant to the candidate's current role, target roles (`search.roles`) and professional goal.

### Working copy

A render-ready YAML holding exactly the PDF content. The template renders it as-is, so every content decision is made here. Text is localized and preformatted:

```yaml
basics:
  name: Jane Doe
  label: Senior software engineer
  profiles:
    - network: GitHub
      url: https://github.com/janedoe
summary:                     # the summary sentences to render
  - Software engineer with 8+ years of experience...
skills:                      # final list in rendering order; years for long track records
  - Java (8+ years)
  - AWS
work:                        # experiences to render, newest first
  - name: Example Corp       # outsourcing: "Employer - Client"
    url: https://example.com # optional
    location: Remote - Lisbon, Portugal   # translated; "Remote - " prefix for remote
    position: Senior software engineer
    startDate: "2021-03"
    endDate: "2023-02"       # omit when current
    highlights:              # only the ones to render, in order
      - Migrated 20+ services...
education:                   # degrees, certifications and awards, newest first
  - title: Bachelor's degree in Computer science
    issuer: Example University
    startDate: "2012"
    endDate: "2016"
languages:
  - language: English
    fluency: Native
```
