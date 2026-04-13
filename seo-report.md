# SEO/AEO/GEO Analysis Report
_Generated: 2026-04-12T11:35:00.000000+00:00 | Files analyzed: 25 new/changed, 0 from cache_

## Business Context Summary

**POL-GAZ Szczecin** is an HVAC / heating systems servicing company located in Szczecin, Poland. Their core offering is boiler servicing and maintenance, including structured service protocol documentation (`protokół serwisowy`) and boiler error code diagnostics (`kody błędów kotłów`). The target audience is **homeowners and facility managers in Poland** seeking boiler servicing, maintenance, or troubleshooting. The business's unique selling proposition is comprehensive boiler service support including error code lookup across major brands (Beretta, Junkers, Buderus, Vaillant, Unical, Saunier Duval) and structured service protocol documentation. The primary conversion goal is to **schedule a boiler service appointment or contact a technician**. The tone is formal. The business has a named expert — Wojciech Podporski — who is a four-time Official Beretta Brand Ambassador with 31+ years of experience.

---

## Global Issues

### 🔴 Schema Conflicts & Missing Site-Wide Elements

| Check | Status | Details |
|-------|--------|---------|
| `WebSite` schema exists exactly once | ❌ **MISSING** | No `WebSite` JSON-LD schema is defined anywhere across all 25 analyzed files. The `global_registry['json_ld_types']` contains only `ItemList` — no `WebSite` type. This prevents Google from generating a Sitelinks Search Box and prevents AI systems from identifying the site entity. |
| `Organization` / `LocalBusiness` schema exists exactly once | ❌ **MISSING** | No `Organization` or `LocalBusiness` JSON-LD schema exists anywhere in the project. `global_registry['json_ld_types']` is empty for these types. This is the **single most critical GEO gap** — AI generative engines (ChatGPT, Perplexity, Gemini) cannot reliably identify, cite, or recommend POL-GAZ Szczecin as an authoritative boiler servicing entity in Poland. |
| `BreadcrumbList` schema on inner pages | ❌ **MISSING** | No `BreadcrumbList` schema was found on any inner page (`/bledy-kotlow/`, `/protokol/`, or brand-specific pages). This reduces navigation clarity for crawlers and eliminates breadcrumb rich results in Google SERPs. |
| `FAQPage` schema present on at least one page | ❌ **MISSING** | Despite having a `FaqSection` component rendered on the homepage and FAQ content in `ContactSection.tsx`, no `FAQPage` JSON-LD schema exists anywhere. This is a critical AEO gap — the site's error code and FAQ content is prime featured snippet material for Polish homeowners. |
| `Person` schema for named expert | ❌ **MISSING** | Wojciech Podporski is named as a 31-year veteran and four-time Beretta Brand Ambassador in `BrandsSection.tsx`, but no `Person` schema exists anywhere. This is a critical E-E-A-T and GEO gap. |
| `HowTo` schema for service protocols | ❌ **MISSING** | The `/protokol/` route describes a boiler service protocol — a natural `HowTo` schema candidate — but no `HowTo` JSON-LD exists anywhere in the project. |
| `sitemap.xml` referenced in `robots.txt` | ⚠️ **UNVERIFIED** | No `robots.txt` or `sitemap.xml` files were included in the analyzed file set. These must be verified separately. |
| No `@type` defined more than once | ✅ **PASS** | `ItemList` is the only JSON-LD type found (in one location). No duplicate schema definitions exist. |

### 🔴 Canonical Consistency Issues

| Check | Status | Details |
|-------|--------|---------|
| No two files claim the same canonical URL | ✅ **PASS** | Only one canonical URL is registered: `/bledy-kotlow/` in `src/app/bledy-kotlow/layout.tsx`. |
| Canonical URLs use consistent format | ❌ **FAIL** | The canonical for `/bledy-kotlow/` is set as a **relative path** (`/bledy-kotlow/`) while the `og:url` in the same file uses the **absolute URL** (`https://polgaz-szczecin.pl/bledy-kotlow/`). Additionally, the homepage (`src/app/page.tsx`) and protocol page (`src/app/protokol/layout.tsx`) have **no canonical URL defined at all**. This inconsistency can cause duplicate content issues across all three key routes. |

### 🔴 H1 Uniqueness Issues

| Check | Status | Details |
|-------|--------|---------|
| Every analyzed page has exactly one H1 | ❌ **FAIL** | `global_registry['h1_usage']` is **completely empty**. No H1 tag has been confirmed on any page. The homepage delegates its H1 to `HeroSection` (a child component not individually analyzed here), but no verification exists that it renders exactly one H1 with a primary keyword. The `/bledy-kotlow/` and `/protokol/` layouts also have no confirmed H1. |
| No two pages share the same H1 text | ⚠️ **UNVERIFIABLE** | Cannot verify — no H1 text has been captured in the registry. |

### 🔴 AEO Coverage Gaps

| Check | Status | Details |
|-------|--------|---------|
| At least one page has `FAQPage` schema | ❌ **MISSING** | As noted above. |
| At least one page has question-phrased `<h2>` headings | ❌ **MISSING** | All analyzed heading content uses declarative statements (e.g., "O firmie POL-GAZ", "Serwis kotłów gazowych renomowanych marek w Szczecinie"). No question-phrased headings were found in any file. This eliminates People Also Ask and featured snippet eligibility for question-format queries from Polish homeowners. |

### 🔴 GEO Coverage Gaps

| Check | Status | Details |
|-------|--------|---------|
| Brand entity schema present and complete | ❌ **MISSING** | No structured entity definition for POL-GAZ exists. Brand name "POL-GAZ" appears in meta titles and image alt text, but never in a JSON-LD schema with name, address, telephone, description, and sameAs fields. |
| At least one `Person` schema for content authorship | ❌ **MISSING** | As noted above — Wojciech Podporski is named but not schema-encoded. |
| Brand + service + location co-occurrence in text | ⚠️ **PARTIAL** | The Header ribbon contains "31 LAT – Najstarszy serwis kotłów w Szczecinie" and AboutSection mentions "POL-GAZ" near "serwis kotłów gazowych" and "Szczecin". However, the brand name "POL-GAZ" does **not** appear in any DOM text node in the Header (only in image alt), breaking entity co-occurrence for AI parsers. |

### 🔴 Critical Homepage Meta Data Gap

The homepage (`src/app/page.tsx`) has **no metadata export whatsoever** — no title, no description, no canonical, no OpenGraph tags. This is the highest-traffic page for a local HVAC business and the primary entry point for "serwis kotłów" searches in Poland.

### 🔴 Protocol Page Blocked from Indexing

The `/protokol/` route (`src/app/protokol/layout.tsx`) is set to `noindex, nofollow`, blocking one of the business's primary keyword targets ("protokół serwisowy") from Google's index entirely.

---

## Per-File Recommendations

### 🔄 src/app/page.tsx _(re-analyzed)_

- **[HIGH | SEO]** Add a Next.js `metadata` export with title (50–60 chars), meta description (120–160 chars with CTA), and canonical URL
  - _Why:_ The homepage has zero metadata defined. `global_registry['meta_tags']` shows no tags registered for this file. BusinessContext targets "serwis kotłów" and "protokół serwisowy" for homeowners in Poland — without a title or description, the homepage cannot rank or display a compelling SERP snippet for these queries.
  - _Example:_
    ```typescript
    export const metadata: Metadata = {
      title: 'Serwis Kotłów Szczecin – POL-GAZ | Kody Błędów i Protokoły Serwisowe',
      description: 'Profesjonalny serwis kotłów gazowych w Szczecinie. Sprawdź kody błędów Beretta, Junkers, Vaillant i innych. Umów wizytę serwisanta POL-GAZ: 601 418 645.',
      alternates: {
        canonical: 'https://polgaz-szczecin.pl/',
      },
    };
    ```

- **[HIGH | AEO]** Add FAQPage JSON-LD schema since `FaqSection` component is rendered on this page
  - _Why:_ `FaqSection` is rendered on the homepage but `global_registry['json_ld_types']` confirms no `FAQPage` schema exists project-wide. BusinessContext.target_audience (homeowners in Poland) searches question-format queries like "dlaczego kocioł pokazuje błąd" — FAQPage schema enables People Also Ask and featured snippets.
  - _Example:_
    ```html
    <script type="application/ld+json">
    {
      "@context": "https://schema.org",
      "@type": "FAQPage",
      "mainEntity": [
        {
          "@type": "Question",
          "name": "Co oznacza kod błędu kotła?",
          "acceptedAnswer": {
            "@type": "Answer",
            "text": "Kod błędu kotła to sygnał diagnostyczny wskazujący na konkretną usterkę. Np. błąd E01 może oznaczać brak zapłonu. Skontaktuj się z serwisem POL-GAZ Szczecin, aby szybko usunąć problem."
          }
        }
      ]
    }
    </script>
    ```

- **[HIGH | GEO]** Add LocalBusiness JSON-LD schema to this page or root layout
  - _Why:_ `global_registry['json_ld_types']` is empty — no entity schema exists anywhere. BusinessContext specifies a Poland-based boiler servicing company whose conversion goal requires AI systems (ChatGPT, Perplexity) to be able to identify and cite POL-GAZ Szczecin for "serwis kotłów" queries.
  - _Example:_
    ```html
    <script type="application/ld+json">
    {
      "@context": "https://schema.org",
      "@type": "LocalBusiness",
      "name": "POL-GAZ Serwis Kotłów",
      "url": "https://polgaz-szczecin.pl",
      "description": "POL-GAZ to najstarszy serwis kotłów gazowych w Szczecinie, działający od 1994 roku. Oferujemy diagnostykę kodów błędów, protokoły serwisowe oraz naprawę kotłów Beretta, Junkers, Buderus, Vaillant, Unical i Saunier Duval.",
      "address": {
        "@type": "PostalAddress",
        "addressLocality": "Szczecin",
        "addressCountry": "PL"
      },
      "telephone": "+48601418645",
      "email": "polgazszczecin@wp.pl",
      "foundingDate": "1994",
      "sameAs": []
    }
    </script>
    ```

- **[HIGH | GEO]** Add WebSite JSON-LD schema to the root layout or this page file
  - _Why:_ `global_registry['json_ld_types']` confirms no `WebSite` schema exists project-wide. This schema establishes the root brand entity for AI systems and enables Google Sitelinks Search Box, supporting branded searches for the boiler servicing business.
  - _Example:_
    ```html
    <script type="application/ld+json">
    {
      "@context": "https://schema.org",
      "@type": "WebSite",
      "name": "POL-GAZ Serwis Kotłów Szczecin",
      "url": "https://polgaz-szczecin.pl",
      "potentialAction": {
        "@type": "SearchAction",
        "target": "https://polgaz-szczecin.pl/?s={search_term_string}",
        "query-input": "required name=search_term_string"
      }
    }
    </script>
    ```

- **[HIGH | SEO]** Verify that `HeroSection` renders exactly one `<h1>` containing a primary keyword such as "serwis kotłów" or "protokół serwisowy"
  - _Why:_ `global_registry['h1_usage']` is empty — no H1 has been confirmed anywhere. The homepage is the primary ranking page for BusinessContext.existing_keywords targeting Polish homeowners.
  - _Example:_
    ```tsx
    // In HeroSection.tsx
    <h1>Profesjonalny Serwis Kotłów w Szczecinie – Kody Błędów i Protokół Serwisowy</h1>
    ```

- **[MEDIUM | GEO]** Ensure at least one section contains a clearly structured, citation-friendly description of the business
  - _Why:_ GEO requires that AI systems can extract a clean factual sentence associating the brand name with "serwis kotłów" and "Szczecin" (Poland). BusinessContext.usp emphasizes comprehensive boiler service support.
  - _Example:_
    ```tsx
    // In AboutSection or ExperienceSection
    <p>POL-GAZ to autoryzowany serwis kotłów gazowych działający w Szczecinie od 1994 roku, oferujący diagnostykę kodów błędów, tworzenie protokołów serwisowych oraz kompleksową obsługę techniczną systemów grzewczych.</p>
    ```

- **[MEDIUM | AEO]** Ensure at least some `<h2>` headings within child components are phrased as questions
  - _Why:_ BusinessContext.target_audience includes homeowners troubleshooting boilers in Poland. Question-phrased headings improve featured snippet capture and People Also Ask placement.
  - _Example:_
    ```tsx
    // In FaqSection.tsx:
    <h2>Jak często należy serwisować kocioł?</h2>
    <h2>Co oznaczają kody błędów kotłów?</h2>
    ```

---

### 🔄 src/app/bledy-kotlow/layout.tsx _(re-analyzed)_

- **[HIGH | GEO]** Add a LocalBusiness JSON-LD schema block
  - _Why:_ `global_registry['json_ld_types']` shows no Organization or LocalBusiness schema exists anywhere in the project. Without this, AI generative engines cannot identify POL-GAZ Szczecin as an authoritative boiler servicing entity — directly undermining the BusinessContext goal of being cited for "serwis kotłów" and "kody błędów kotłów."
  - _Example:_
    ```json
    {
      "@context": "https://schema.org",
      "@type": "LocalBusiness",
      "name": "POL-GAZ Szczecin",
      "url": "https://polgaz-szczecin.pl",
      "description": "POL-GAZ Szczecin świadczy profesjonalny serwis kotłów gazowych, diagnostykę kodów błędów oraz przeglądy instalacji grzewczych na terenie Szczecina i okolic.",
      "address": {
        "@type": "PostalAddress",
        "addressLocality": "Szczecin",
        "addressCountry": "PL"
      },
      "telephone": "+48601418645"
    }
    ```

- **[HIGH | AEO]** Add FAQPage JSON-LD schema for the most searched boiler error code questions per brand
  - _Why:_ `global_registry['json_ld_types']` shows no FAQPage schema exists. BusinessContext.existing_keywords include brand-specific error codes (e.g., "błąd F22 Vaillant", "błąd A1 Junkers") which are high-intent AEO queries from Polish homeowners — exactly the target audience.
  - _Example:_
    ```json
    {
      "@context": "https://schema.org",
      "@type": "FAQPage",
      "mainEntity": [
        {
          "@type": "Question",
          "name": "Co oznacza błąd F22 w kotle Vaillant?",
          "acceptedAnswer": {
            "@type": "Answer",
            "text": "Błąd F22 w kotle Vaillant oznacza brak wody lub za niskie ciśnienie wody w instalacji. Należy uzupełnić ciśnienie do poziomu 1–1,5 bar. Jeśli problem się powtarza, skontaktuj się z serwisem POL-GAZ: 601 418 645."
          }
        }
      ]
    }
    ```

- **[HIGH | SEO]** Replace the relative canonical URL with the full absolute URL
  - _Why:_ The canonical is currently a relative path `/bledy-kotlow/` while `og:url` uses `https://polgaz-szczecin.pl/bledy-kotlow/`. Inconsistency can confuse crawlers. Next.js Metadata API supports absolute canonical URLs.
  - _Example:_
    ```typescript
    // Before:
    alternates: { canonical: '/bledy-kotlow/' }
    // After:
    alternates: { canonical: 'https://polgaz-szczecin.pl/bledy-kotlow/' }
    ```

- **[MEDIUM | SEO]** Expand the title tag from 41 characters to the 50–60 character optimal range
  - _Why:_ BusinessContext confirms the target location is Szczecin/Poland and primary keywords include "kody błędów kotłów." The current title has room for a stronger keyword and location signal.
  - _Example:_
    ```
    // Before (41 chars):
    'Kody Błędów Kotłów - POL-GAZ Szczecin'
    // After (54 chars):
    'Kody Błędów Kotłów Szczecin - Serwis POL-GAZ'
    ```

- **[MEDIUM | SEO]** Rewrite the meta description to end with a direct CTA aligned with the conversion goal
  - _Why:_ BusinessContext.conversion_goal is "Schedule a boiler service appointment or contact a technician." The current description ends with a phone number but lacks an imperative call-to-action.
  - _Example:_
    ```
    // Before:
    'Znajdź kod błędu swojego kotła i dowiedz się jak go naprawić. Kody błędów Beretta, Junkers, Buderus, Vaillant, Unical, Saunier Duval. Serwis 601 418 645'
    // After:
    'Znajdź kod błędu swojego kotła – Beretta, Junkers, Vaillant, Buderus i więcej. Umów serwis lub zadzwoń do technika: 601 418 645. Szybka pomoc w Szczecinie.'
    ```

- **[MEDIUM | AEO]** Add HowTo JSON-LD schema for common boiler error resolution steps
  - _Why:_ BusinessContext.target_audience searches for "jak naprawić kocioł" and "rozwiązanie błędu kotła" — process-oriented queries. No HowTo schema exists anywhere in the global_registry.
  - _Example:_
    ```json
    {
      "@context": "https://schema.org",
      "@type": "HowTo",
      "name": "Jak usunąć błąd F22 w kotle Vaillant",
      "step": [
        {"@type": "HowToStep", "name": "Sprawdź ciśnienie wody", "text": "Sprawdź manometr kotła – ciśnienie powinno wynosić 1–1,5 bar."},
        {"@type": "HowToStep", "name": "Uzupełnij wodę", "text": "Otwórz zawór uzupełniający instalację do osiągnięcia prawidłowego ciśnienia."},
        {"@type": "HowToStep", "name": "Zresetuj kocioł", "text": "Naciśnij przycisk reset na kotle. Jeśli błąd wraca, skontaktuj się z serwisem POL-GAZ Szczecin: 601 418 645."}
      ]
    }
    ```

- **[MEDIUM | GEO]** Expand the OpenGraph description to include brand name, location, and expertise claim
  - _Why:_ The current og:description is 61 characters and generic. For GEO, AI models use OG metadata as a factual source. BusinessContext identifies POL-GAZ Szczecin as the authoritative entity.
  - _Example:_
    ```
    // Before:
    'Znajdź kod błędu swojego kotła i dowiedz się jak go naprawić'
    // After:
    'POL-GAZ Szczecin – baza kodów błędów kotłów gazowych. Diagnostyka i serwis Beretta, Junkers, Vaillant, Buderus w Szczecinie. Zadzwoń: 601 418 645.'
    ```

- **[LOW | SEO]** Rename or reference the OG image with lowercase extension
  - _Why:_ Linux-based servers (common for Next.js deployments) are case-sensitive. The uppercase `.WebP` extension may cause a 404 for social preview images.
  - _Example:_
    ```typescript
    // Before:
    url: '/images/hero-team.WebP'
    // After:
    url: '/images/hero-team.webp'
    ```

---

### 🔄 src/app/protokol/layout.tsx _(re-analyzed)_

- **[HIGH | SEO]** Remove or conditionally apply the `noindex, nofollow` robots directive
  - _Why:_ BusinessContext lists "protokół serwisowy" as a primary target keyword and the conversion goal is scheduling service appointments. Blocking this page from indexation directly eliminates a valuable SEO asset targeting homeowners and facility managers in Poland searching for boiler service protocols.
  - _Example:_
    ```typescript
    // Remove the robots field entirely, or set:
    robots: {
      index: true,
      follow: true,
    }
    ```

- **[HIGH | SEO]** Expand the title tag to 50–60 characters, incorporating "protokół serwisowy"
  - _Why:_ BusinessContext identifies "protokół serwisowy" as a core keyword. The current title "Protokół - Pol-Gaz" is only 20 characters and contains neither the full keyword phrase nor a geographic qualifier for Poland.
  - _Example:_
    ```
    // Before:
    title: 'Protokół - Pol-Gaz'
    // After:
    title: 'Protokół Serwisowy Kotła | POL-GAZ Serwis Szczecin'
    ```

- **[HIGH | SEO]** Add a meta description of 120–160 characters with CTA
  - _Why:_ No meta description exists. BusinessContext.conversion_goal is scheduling a boiler service appointment — the meta description is a key CTR driver from search results for Polish homeowners.
  - _Example:_
    ```
    description: 'Sprawdź nasz protokół serwisowy kotła — szczegółowe kroki przeglądu i konserwacji. Umów wizytę serwisanta POL-GAZ w Szczecinie już dziś: 601 418 645.'
    ```

- **[MEDIUM | SEO]** Add a canonical URL tag
  - _Why:_ `global_registry['canonical_urls']` shows this route has no canonical. Without it, duplicate content risks increase, especially if accessible via multiple URL patterns.
  - _Example:_
    ```typescript
    alternates: {
      canonical: 'https://polgaz-szczecin.pl/protokol/',
    }
    ```

- **[HIGH | GEO]** Add Organization or LocalBusiness JSON-LD schema
  - _Why:_ `global_registry['json_ld_types']` shows zero Organization/LocalBusiness types project-wide. Without this, AI engines cannot reliably identify POL-GAZ as a boiler servicing business in Poland.
  - _Example:_
    ```html
    <script type="application/ld+json">
    {
      "@context": "https://schema.org",
      "@type": "LocalBusiness",
      "name": "POL-GAZ Serwis Kotłów",
      "url": "https://polgaz-szczecin.pl",
      "description": "POL-GAZ świadczy profesjonalny serwis kotłów grzewczych w Szczecinie, oferując protokoły serwisowe, diagnostykę kodów błędów i konserwację urządzeń grzewczych.",
      "address": {
        "@type": "PostalAddress",
        "addressLocality": "Szczecin",
        "addressCountry": "PL"
      },
      "telephone": "+48601418645"
    }
    </script>
    ```

- **[MEDIUM | AEO]** Add HowTo JSON-LD schema for the boiler service protocol
  - _Why:_ `global_registry['json_ld_types']` shows no HowTo schema anywhere. A "protokół serwisowy" page naturally maps to HowTo schema — enabling rich results and direct answers for Polish homeowners and facility managers asking how a boiler service is performed.
  - _Example:_
    ```json
    {
      "@context": "https://schema.org",
      "@type": "HowTo",
      "name": "Protokół serwisowy kotła grzewczego",
      "description": "Krok po kroku: jak przebiega przegląd i serwis kotła przez technika POL-GAZ.",
      "step": [
        {"@type": "HowToStep", "name": "Kontrola szczelności", "text": "Technik sprawdza szczelność instalacji gazowej i wodnej."},
        {"@type": "HowToStep", "name": "Czyszczenie palnika", "text": "Palnik jest czyszczony i regulowany zgodnie z parametrami producenta."}
      ]
    }
    ```

---

### 🔄 src/components/Header.tsx _(re-analyzed)_

- **[HIGH | GEO]** Add a LocalBusiness JSON-LD schema block to the Header component or a shared layout file
  - _Why:_ `global_registry['json_ld_types']` is empty. The Header is a sitewide component and the ideal injection point for a site-wide entity schema. BusinessContext requires AI systems to identify POL-GAZ Szczecin as a named boiler servicing entity.
  - _Example:_
    ```html
    <script type="application/ld+json">
    {
      "@context": "https://schema.org",
      "@type": "LocalBusiness",
      "name": "POL-GAZ Serwis Kotłów",
      "url": "https://polgaz-szczecin.pl",
      "telephone": "+48601418645",
      "email": "polgazszczecin@wp.pl",
      "description": "POL-GAZ to najstarszy serwis kotłów w Szczecinie, działający od ponad 31 lat. Oferujemy serwis kotłów, protokoły serwisowe oraz diagnostykę kodów błędów kotłów.",
      "address": {
        "@type": "PostalAddress",
        "addressLocality": "Szczecin",
        "addressCountry": "PL"
      },
      "foundingDate": "1993"
    }
    </script>
    ```

- **[HIGH | GEO]** Add visible brand name text "POL-GAZ" adjacent to the logo image in the header
  - _Why:_ Currently "POL-GAZ" only appears in image alt text, not in any DOM text node. AI/LLM crawlers parsing the page cannot find "POL-GAZ" co-occurring with "serwis kotłów" or "Szczecin" in text form. BusinessContext requires brand entity co-occurrence with industry terms.
  - _Example:_
    ```tsx
    // Add visible or screen-reader-accessible text:
    <span className="sr-only">POL-GAZ</span>
    // Or add a visible wordmark next to the logo
    ```

- **[HIGH | GEO]** Improve the image alt text to include primary keyword and location
  - _Why:_ BusinessContext.existing_keywords include "serwis kotłów" and the business is in Szczecin. The current alt "Pol-Gaz Logo" is generic and misses the only text-node opportunity for brand-keyword co-occurrence in the header.
  - _Example:_
    ```
    // Before:
    alt='Pol-Gaz Logo'
    // After:
    alt='POL-GAZ – serwis kotłów Szczecin, ponad 31 lat doświadczenia'
    ```

- **[MEDIUM | SEO]** Wrap all static phone number display text in `<a href="tel:">` tags
  - _Why:_ BusinessContext.conversion_goal is to schedule a service or contact a technician. Making all phone number instances clickable improves mobile conversion and provides structured contact signals for crawlers.
  - _Example:_
    ```tsx
    // Before:
    <div className='text-lg lg:text-2xl font-bold text-blue-900'>601 418 645</div>
    // After:
    <a href='tel:+48601418645' aria-label='Zadzwoń do POL-GAZ serwis kotłów' className='text-lg lg:text-2xl font-bold text-blue-900'>601 418 645</a>
    ```

- **[MEDIUM | GEO]** Add aria-label attributes to both `<nav>` elements to distinguish desktop and mobile navigation
  - _Why:_ Multiple unlabeled nav landmarks create ambiguity for crawlers and AI parsers. BusinessContext targets homeowners in Poland — accessibility and machine-readability reinforce technical SEO quality signals.
  - _Example:_
    ```tsx
    // Before:
    <nav className='hidden lg:flex space-x-6'>
    // After:
    <nav className='hidden lg:flex space-x-6' aria-label='Główna nawigacja – POL-GAZ serwis kotłów'>
    ```

- **[MEDIUM | SEO]** Update the "Usługi" navigation anchor label to be keyword-rich (e.g., "Serwis Kotłów")
  - _Why:_ BusinessContext.existing_keywords include "serwis kotłów." Generic labels like "Usługi" waste anchor text keyword opportunity in the sitewide navigation appearing on every page.
  - _Example:_
    ```typescript
    // Before:
    { href: '#uslugi', label: 'Usługi' }
    // After:
    { href: '#