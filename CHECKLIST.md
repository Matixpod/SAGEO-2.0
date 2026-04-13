# SEO / AEO / GEO Analysis Checklist

This file is injected into the system prompt of every File Agent and the Orchestrator.
It defines exactly what each agent must check and report on.

---

## Pre-Analysis Framework Detection

Before applying any per-file rule below, identify the framework and respect its
inheritance model. A file is **not** missing something that it provably inherits
from a parent file. Every file analysis receives a `FILE CONTEXT` block listing
the layout chain, inherited metadata fields, inherited JSON-LD types, and any
H1 found in imported components — consult it before claiming anything is
missing.

### Next.js App Router (`src/app/` or `app/`)

- `layout.tsx` wraps every page beneath it. Any `export const metadata` or
  `export async function generateMetadata` defined in a layout **applies to all
  pages under that segment** unless explicitly overridden.
- A `<script type="application/ld+json">` embedded in `layout.tsx` makes that
  JSON-LD schema site-wide — do **not** flag descendant pages as "missing" that
  schema type.
- Page components (`page.tsx`) often delegate visual structure to imported
  components (e.g. `HeroSection`, `Hero`, `PageHeader`). The H1 frequently
  lives in those components — verify `h1_in_components` before recommending
  "add an H1".
- When recommending a metadata or schema addition on a page, first check the
  full layout chain. If a parent layout already defines it, the page inherits
  it; do not recommend a duplicate.

### Next.js Pages Router (`src/pages/` or `pages/`)

- `_app.tsx` and `_document.tsx` are site-wide wrappers. Meta tags or JSON-LD
  declared there apply to every route.
- Per-page `<Head>` from `next/head` overrides site-wide tags for that route
  only — check both the document/app wrapper and the page itself before
  calling a tag "missing".

### Astro (`src/layouts/`, `src/pages/`)

- Astro layouts (`src/layouts/*.astro`) wrap pages via `<slot />`. Anything in
  the layout's `<head>` block is inherited by every page that uses that
  layout.
- A page that imports a layout inherits its meta tags and JSON-LD. Flag only
  what the page itself should override (e.g. page-specific `<title>`).

### General Rule

If you cannot positively verify that an element is absent from **both** the
file being analyzed **and** every parent/wrapper that file inherits from, do
not flag it as missing. Prefer a lower-confidence finding ("consider
verifying…") over a false positive. Sub-type equivalence counts: an existing
`HVACBusiness` / `Plumber` / `Attorney` schema satisfies a request for
`LocalBusiness`; `BlogPosting` / `NewsArticle` satisfies `Article`.

---

## How to use this checklist

For each item:
- If the element is **present and correct** → no recommendation needed
- If the element is **missing** → add a `high` or `medium` recommendation
- If the element is **present but conflicting with global_registry** → flag as conflict,
  add recommendation explaining which file should own the element
- Always tie recommendations to `BusinessContext` — generic advice is not acceptable

---

## SEO Checklist

### Title Tag
- [ ] Present in `<head>`
- [ ] Length: 50–60 characters (flag if shorter than 30 or longer than 70)
- [ ] Contains the page's primary keyword
- [ ] Aligned with `BusinessContext.existing_keywords`
- [ ] Unique across the project (check `global_registry["meta_tags"]`)

### Meta Description
- [ ] Present in `<head>`
- [ ] Length: 120–160 characters
- [ ] Contains a call-to-action related to `BusinessContext.conversion_goal`
- [ ] Does not duplicate another page's meta description

### Canonical Tag
- [ ] Present
- [ ] URL matches the page's intended canonical (no trailing slash inconsistency)
- [ ] Not in conflict with another file in `global_registry["canonical_urls"]`

### Heading Structure
- [ ] Exactly one `<h1>` per page
- [ ] `<h1>` contains primary keyword and aligns with `BusinessContext`
- [ ] `<h2>` / `<h3>` hierarchy is logical (no skipped levels)
- [ ] Headings are not purely decorative (contain meaningful keyword-bearing text)

### Images
- [ ] All `<img>` tags have `alt` attributes
- [ ] `alt` text is descriptive, not "image" or empty
- [ ] Consider whether `alt` text includes relevant keywords naturally

### Robots / Indexability
- [ ] No `<meta name="robots" content="noindex">` on pages that should be indexed
- [ ] `robots.txt` in project root (flag absence as a global issue)

### Internal Linking
- [ ] Page links to other relevant pages in the project
- [ ] Anchor text is descriptive (not "click here")
- [ ] Based on other files discovered in `file_list`, identify missed linking opportunities

---

## AEO Checklist (Answer Engine Optimization)

AEO prepares content to be surfaced as direct answers in search results (featured snippets,
People Also Ask, voice search). All recommendations must reference `BusinessContext.target_audience`.

### FAQ / Q&A Content
- [ ] If the page has Q&A content: `FAQPage` schema is present
- [ ] If `FAQPage` is recommended: check `global_registry["json_ld_types"]` first —
      do not recommend adding it if already present on another page
- [ ] FAQ questions reflect pain points of `BusinessContext.target_audience`
- [ ] Each answer is concise (40–60 words) and directly answers the question

### HowTo Schema
- [ ] If the page explains a process/steps: `HowTo` schema is present
- [ ] Steps are numbered and individually labeled

### Speakable Schema
- [ ] If the page has a summary paragraph suitable for voice search: `speakable` is present
- [ ] Speakable content is 1–3 sentences, factual, and answers a likely voice query

### Heading Strategy for AEO
- [ ] At least some `<h2>` headings are phrased as questions
  (e.g., "How much does X cost?" rather than "Pricing")
- [ ] Content directly beneath question headings answers the question in the first sentence

### Featured Snippet Readiness
- [ ] At least one section has a clear definition, list, or table that could be extracted
- [ ] Definition-style content uses the format: "[Term] is [definition]."

---

## GEO Checklist (Generative Engine Optimization)

GEO prepares content to be accurately cited and referenced by AI systems (ChatGPT, Perplexity,
Gemini, Claude). Focus: entity clarity, factual density, E-E-A-T signals.

### Entity Definition
- [ ] The brand/business is clearly defined as a named entity on at least one page
- [ ] `Organization` or `LocalBusiness` schema is present somewhere in the project
      (check `global_registry["json_ld_types"]` — flag absence as a global issue)
- [ ] Schema includes: `name`, `url`, `description`, `address` (if local), `sameAs` (social profiles)

### Author / Expert Signals
- [ ] Content pages (blog, articles) have a visible author byline
- [ ] `Person` schema present for authors with: `name`, `jobTitle`, `url`
- [ ] Author credentials or experience mentioned in content (E-E-A-T: Experience + Expertise)

### Citation-Friendly Structure
- [ ] Factual claims are specific and verifiable (avoid vague claims like "the best in the industry")
- [ ] Statistics or data points cite a source (even if just "according to [source]")
- [ ] Content is structured so an LLM can extract a clean factual sentence about the business

### Brand Entity Co-occurrence
- [ ] Brand name appears near relevant industry terms
  (e.g., "Acme Agency, a Warsaw-based SEO firm" — not just "Acme Agency")
- [ ] Synonyms and related terms from `BusinessContext.existing_keywords` appear naturally

### E-E-A-T Signals
- [ ] Experience: real examples, case studies, or specific results mentioned
- [ ] Expertise: author credentials or company specialization stated clearly
- [ ] Authoritativeness: external references or press mentions linked (if any exist)
- [ ] Trustworthiness: contact info, privacy policy, and terms accessible from the page

### Structured Fact Density
- [ ] Key facts about the business are present in structured form (schema or definition lists)
- [ ] At least one `description` field in schema is a complete, self-contained sentence
      that accurately summarizes the business — suitable for AI to quote directly

---

## Global-Level Checks (Orchestrator only)

These checks require seeing the whole project — only the Orchestrator performs them.

### Schema Conflicts
- [ ] No `@type` is defined more than once across the project
      (e.g., two files both define `WebSite` — flag which one to keep)
- [ ] `WebSite` schema exists exactly once (typically in layout/root file)
- [ ] `Organization`/`LocalBusiness` schema exists exactly once

### Missing Site-Wide Elements
- [ ] `WebSite` schema present somewhere
- [ ] `Organization` or `LocalBusiness` schema present somewhere
- [ ] `BreadcrumbList` schema present on at least inner pages
- [ ] `sitemap.xml` exists and is referenced in `robots.txt`

### Canonical Consistency
- [ ] No two files claim the same canonical URL
- [ ] Canonical URLs use consistent format (with or without trailing slash — pick one)

### H1 Uniqueness
- [ ] No two pages share the same H1 text
- [ ] Every analyzed page has exactly one H1

### AEO Coverage
- [ ] At least one page has `FAQPage` schema
- [ ] At least one page has question-phrased `<h2>` headings

### GEO Coverage
- [ ] Brand entity schema present and complete
- [ ] At least one author/Person schema if the site has content pages
