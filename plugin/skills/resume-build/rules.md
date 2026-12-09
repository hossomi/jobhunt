# Resume content rules

## Behavior

- NON-NEGOTIABLE: MUST NOT fabricate experience, skills, dates, metrics, professional goal, education, certifications, publications or projects. Use only what the profile states or the user answers. If a skill, date or metric would help, ASK.
- AVOID rewording the profile unnecessarily. Only fix obvious typos and formatting.
- IGNORE soft skills. Only hard skills matter.
- IGNORE baseline skills: those expected of any professional of the area (e.g. Git and Agile for any developer, HTML for any web developer, software architecture and E2E testing for any senior developer).
- MUST NOT translate terms used as-is in the target locale's tech industry (e.g. Portuguese uses "deployment pipeline", not "esteira de implantação").
- Collect all questions and ask them one by one, interview style, with suggested options.

## Writing style

- PREFER `~x` over "about x" and `x+` over "over/more than x", unless the notation is already used too often in the same sentence. Same for their equivalents in other locales.
- Keep sentences short and scannable.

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

## YAML resume

YAML resume files use the [JSON Resume](https://jsonresume.org/schema) structure and field names (never translated). They are not sent to anyone: they hold all profile information in a resume-friendly form and are the source of the PDFs.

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
  - `level`: one of `skill-levels` in the locale file (high to low), derived from experience: low for skills used punctually or only migrated away from; high for skills used consistently for years, in notable accomplishments or across experiences. A subarea MAY be split across levels.
- `languages[].fluency`: one of `language-levels` in the locale file (high to low).

## PDF resumes

PDFs are sent to recruiters and application forms. They hold the most relevant points of the YAML resume, not all of it.

- At most 2 pages. Otherwise drop the oldest work experiences and WARN the user.
- An experience is never split across pages (the template keeps each one together).
- Max 5 highlights per experience, sorted by relevance. MUST NOT drop highlights while they fit, unless they ONLY reference low-level or baseline skills. MUST keep leadership and mentoring highlights (leading, planning, training, presenting). When forced to drop, drop the least relevant non-leadership ones first.
- All locales have the same content: same skills, highlights and order. Only the locale changes.
- Single column text only. NO emojis, icons, graphics or gauges (ATS-friendly).
- General-purpose: PREFER the information most relevant to the candidate's current role, target roles (`search.roles`) and professional goal.

### Working copy

A render-ready YAML in one locale: a copy of the [YAML resume](#yaml-resume), same structure, with the PDF content selection applied. Every content selection is made here; the template only decides how to render it.

- MUST be generated from the original YAML resume, with only the changes listed below:
  - Drop the low-level skills, keeping only the two top levels from the locale `skill-levels` list. CONFIRM with the user.
  - Append the years of a long track record (5+ years) to a skill keyword (e.g. `Java (8+ years)`). Count from the start of the first experience to the end of the last experience (today if current) whose `keywords` include it. CONFIRM with the user which skills to append it to.
  - Drop least relevant highlights to keep the highlight and page limits as stated in [PDF resume rules](#pdf-resumes). PREFER dropping from oldest work experiences first. MAY drop entire work experiences if the page count exceeds the allowed limit even when all highlights are within limits.
- Never add content that is not in the YAML resume.
