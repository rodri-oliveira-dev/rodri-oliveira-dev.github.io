# The architecture behind this portfolio

**Case study · software architecture · editorial review: 2026-12-08 · published estimated reading time: 9 min at 200 words/min**

I built this portfolio to present my work, the projects I can share, and the way I approach software engineering. At first, the site needed to make content in Portuguese, English and Spanish easy to find and read. Static pages met that need. Later, offline reading, updates to installed copies, optional notifications and structured information for agents raised new questions. Each addition came with its own maintenance cost and limits. The architecture is a record of those choices, rather than a design that was complete from day one.

## At a glance

GitHub Pages still serves the public static site, with Cloudflare at the custom domain. Visitors can install the PWA where supported and explicitly save case studies to read offline. A separate Azure API handles Web Push subscriptions and sending. GitHub Actions validates and coordinates releases; Terraform describes the Azure resources. The [first architecture decision](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/blob/main/docs/adr/0001-manter-portfolio-estatico-no-github-pages.md) remains the governing boundary: public content belongs on Pages, while trusted execution, data and secrets belong in a separate service.

## A static beginning

A personal portfolio needs to present a career, a resume, case studies and publications. Readers do not need accounts to explore those pages. Versioned HTML, CSS and JavaScript on GitHub Pages provided a practical starting point. It kept day-to-day operations small and made editorial changes traceable in Git. The portfolio can still describe my work if the notification API is unavailable.

That choice also drew a clear line. Pages serves files; it does not run application code or protect a private sending key. A feature requiring those capabilities needs its own component and an explicit browser contract. Static hosting did not remove the work of maintaining translations, canonical URLs, accessibility or consistent releases. It simply kept that work proportionate to a content site.

## When the site gained application features

[ADR 0002](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/blob/main/docs/adr/0002-oferecer-pwa-progressiva-com-suporte-offline.md) introduced installation and offline navigation as progressive features. The pages remain understandable without JavaScript; a Service Worker adds caching where the browser supports it. The policy later became more deliberate. Essential institutional pages are prepared in the app shell. Case studies enter a separate saved cache only after a visitor chooses to keep them. This avoids downloading the whole editorial collection during the first visit. [ADR 0029](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/blob/main/docs/adr/0029-propor-integridade-e-leitura-offline-do-pwa.md) records the content-based shell revision and storage limits.

Navigation prefers the network and uses a local copy when it fails. That improves freshness, yet the offline path requires a previously installed worker and available browser storage. Hash checks keep an incomplete shell from replacing the active worker; they cannot make GitHub Pages publish every file atomically. An update normally waits for open tabs to close, with an assisted activation option. Saved studies live apart from the short-lived runtime cache. There is a limit of ten saved studies, and the browser can evict them. A saved case study needs its local diagrams alongside the HTML; external links still need a connection. Installation prompts, shortcuts and notification support differ across browsers and devices, so none of them can be a prerequisite for reading the page.

## Why Web Push needed a backend

Optional notifications changed the nature of the data and work involved. A subscription must be recorded and revoked, while the private sending key must stay outside public JavaScript. Campaigns need deduplication and controlled processing. The browser calls an Azure Functions API running .NET isolated directly over HTTPS for subscription management. GitHub Pages is not an API proxy. Cosmos DB stores the state; Storage Queue separates campaign coordination from sending. A queue worker checks the required state, obtains secrets from Key Vault and attempts delivery through Web Push services. Managed identities and GitHub Actions OIDC reduce dependence on long-lived credentials. The [lifecycle documentation](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/blob/main/docs/pwa-web-push-lifecycle.md), backend code and ADRs describe the details.

Consent and revocation belong to that full lifecycle. Queues and idempotency help with retries and duplicate work, but they do not establish exactly-once processing. Delivery also depends on push providers, permissions and the device. Provider acceptance does not show that a person saw a notification. [Issue #136](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/issues/136) records an operational acceptance within a limited scope; [#258](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/issues/258) records remaining monitoring. Their closure does not establish universal delivery or legal certification.

## Reconsidering the cloud choice

The first backend proposal used Cloud Run, Firestore and Secret Manager on GCP. [ADR 0004](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/blob/main/docs/adr/0004-planejar-backend-separado-para-web-push.md) also considered managed notifications and Cloudflare Workers with D1. That proposal was superseded before any production GCP data or service migration. [ADR 0009](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/blob/main/docs/adr/0009-adotar-azure-para-web-push-por-custo.md) records the documented reason: the initial financial commitment for the GCP account did not fit the portfolio's uncertain subscription volume. An AWS account setup did not proceed either. Azure became the backend platform while Pages remained the site host.

Managed, serverless components avoid keeping a server running for a peripheral feature. Terraform and manual releases make changes reviewable, but bring plans, permissions, potential charges and partial rollback. A budget and alerts help observe spending; they do not cap it. This history does not make Azure universally preferable to GCP. Another team, region, workload or pricing arrangement could reasonably lead elsewhere.

## The deployed boundaries

![C4 context diagram: visitors and compatible agents reach the static site through Cloudflare and GitHub Pages; the browser contacts the Azure Web Push backend directly.](context.en.svg)

**Context diagram in words.** Visitors and compatible agents request public content through the Cloudflare edge and GitHub Pages. The browser calls the Azure backend directly to manage Web Push subscriptions. That backend uses persistence, a queue and secret management. Asynchronous sends pass through Web Push services and may reach the browser. Agents can read public portfolio information, never subscription data.

![C4 container diagram: browser, Cloudflare, Pages, Functions API, Cosmos DB, Storage Queue, send worker, Key Vault, GitHub Actions and Web Push services.](containers.en.svg)

**Container diagram in words.** The browser retrieves HTML, CSS and JavaScript through Cloudflare from Pages. It makes a separate HTTPS call to the Functions API for Web Push; the API stores subscriptions in Cosmos DB. Once publication is confirmed, GitHub Actions coordinates campaigns and places messages on the queue. A worker consumes those messages, reads the necessary state, retrieves secrets through Key Vault and attempts to send through Web Push services. Solid lines denote synchronous calls; dashed lines denote enqueueing, consumption and eventual delivery. Pages does not proxy the API.

## Security evolved with the public surface

Moving to `rodrioliveira.com` separated the canonical address from the hosting domain. Cloudflare now participates in DNS, DNSSEC, TLS and edge policies, while Pages still serves the static files. HTML CSP, Trusted Types where applicable, API-specific CORS, response headers and data-access restrictions protect different boundaries. No one control replaces the others. Versioned policy expresses intent; HTTP observations and browser testing show what is actually deployed.

The distinction matters today. [Issue #202](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/issues/202) closed for the domain cutover, transferring remaining hardening work to [#311](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/issues/311). As of 7 December 2026, five CSP classes had been prepared in Report-Only and partial HTTP checks were recorded; general enforcement and functional sign-off remained open. [Issue #269](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/issues/269) still required strict DAST and further triage, including the isolated backend harness. In the [documented frontend scan of 6 December 2026](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/blob/main/docs/security/owasp-zap-findings.md), 31 GET requests produced 10 Medium and 25 Informational alert instances, with no High or Low. These are occurrences to investigate, not confirmed vulnerabilities; a clean scan would not certify universal security. Data minimization, Dependabot, dependency analysis and human review remain part of the work, with residual risk.

## Delivery and architectural memory

GitHub Actions checks HTML, SEO, languages, accessibility, PWA behavior, workflow security and other contracts. Lighthouse and SonarQube Cloud provide quality signals within their measured scope, not a measurement of every real visitor. Editorial automation imports publications into versioned catalogs. An eligible Site Only release can publish content and frontend files without provisioning Azure; Full coordinates infrastructure, backend and site when required. [ADRs 0012 and 0025](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/tree/main/docs/adr) and the [release guide](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/blob/main/docs/release-workflows.md) define the gates. Restoring a backend package does not automatically roll back Terraform, data or already published pages. Recovery depends on where a release stopped.

I record consequential choices in ADRs with context, alternatives and consequences. Some are accepted, some remain proposals, and the GCP decisions were superseded. ADR Guard checks structure and links, not the quality of the decision. Specifications, issues, PRs, commits and validation results preserve the path from need to implementation. I use AI assistance to investigate and build, while code review and architectural acceptance remain human responsibilities. That discipline takes time, but it helps keep the site, PWA, backend and release policies consistent.

## Making public information easier to discover

Static Agent Readiness contracts expose structured public information. On compatible browsers, WebMCP can also offer local, read-only tools to query portfolio facts. It is experimental and optional. HTML, links, SEO and the three language versions remain the primary experience. [ADR 0021](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/blob/main/docs/adr/0021-publicar-contratos-estaticos-agent-readiness.md) and the [WebMCP guide](https://rodrioliveira.com/docs/webmcp.en.md) describe the contract and its limits. Structured public information does not grant an agent access to private subscriptions, and WebMCP is not a requirement for other sites.

## What I take from the work

Looking back, I see a static site that acquired specific capabilities as needs appeared. The PWA improved resilience but required a cache and update policy. Web Push introduced consent, data and cloud operations. A custom domain brought edge controls and verification work. Today's choices suit this project, with storage, compatibility, cost and validation limits still visible. I will revisit this study and its ADRs when topology, integration contracts, security controls or PWA policy change materially. Routine releases do not warrant rewriting the story. Adding components for their own sake would make the portfolio harder to maintain; the useful lesson has been to keep responsibilities clear and reassess decisions as the context changes.

### Further reading

[Portfolio source and history](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io) · [ADR index](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/blob/main/docs/adr/README.md) · [PWA policy](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/blob/main/docs/pwa.md) · [Release guide](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/blob/main/docs/release-workflows.md) · [DAST status](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/issues/269) · [Edge hardening](https://github.com/rodri-oliveira-dev/rodri-oliveira-dev.github.io/issues/311).
