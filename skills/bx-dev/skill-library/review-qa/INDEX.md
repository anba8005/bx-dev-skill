# Review & QA Skills

Skills for code review, quality review, website audit, security pentesting,
performance checks, API testing, accessibility audit, E2E browser testing, and
user insight synthesis.

## Shared References

- **`../references/cmux-browser.md`** — Read before substantive cmux browser work. Covers command patterns, troubleshooting, React forms, browser isolation, and screenshots.

## Disambiguation

- **Review a PR / git diff?** -> `code-review-expert`
- **Establish review standards or assess quality methodology?** -> `code-quality-review`
- **Handling review / QA / CI / subagent findings?** -> `receiving-code-review`
- **Requesting an independent review after implementation?** -> `requesting-code-review`
- **Implementing from acceptance criteria test-first?** -> `atdd`
- **Generate API tests automatically?** -> `api-test-suite-builder`
- **Audit a live website broadly?** -> `audit-website`
- **Check web performance / Core Web Vitals?** -> `performance-audit`
- **Security-test a live website?** -> `security-pentest`
- **Audit accessibility of existing code?** -> `a11y-audit`
- **Test a web app in browser / E2E?** -> `webapp-testing`
- **Do user research / create personas / synthesize interviews?** -> `user-insight-synthesis`

## Code Review

- **code-review-expert** [155 lines] [review, SOLID, architecture, security, git-diff, refactoring, PR] — Current-diff code review. Use when reviewing specific git changes, PR diffs, staged/unstaged work, architecture risks, SOLID issues, security concerns, and actionable findings. Not for general review methodology.
- **code-quality-review** [301 lines] [review, quality, anti-patterns, feedback, technical-debt, maintainability] — Code quality review methodology. Use when establishing review standards, assessing codebase quality, identifying maintainability risks, mentoring through review feedback, or auditing code quality dimensions. Not for reviewing one current diff.
- **receiving-code-review** [213 lines] [review-feedback, QA, CI, findings, validation, pushback] — Review-finding intake workflow. Use when handling user, reviewer, QA, CI, or subagent findings; verify each item against codebase reality before fixing or pushing back. Not for ordinary status updates.
- **requesting-code-review** [103 lines] [review-request, diff, risks, verification, handoff] — Review-request preparation. Use when an independent review is warranted after a meaningful implementation slice or before merge/PR, with requirements, diff scope, risks, and verification evidence. Not for tiny mechanical edits.

## Test-Driven Development

- **atdd** [955 lines] [ATDD, TDD, red-green-refactor, acceptance-criteria, test-first] — Acceptance Test-Driven Development reference. Use when implementing a story or feature from acceptance criteria and converting AC into acceptance/unit tests before implementation. Not for manual browser QA.

## Testing

- **api-test-suite-builder** [177 lines] [API-testing, endpoint-discovery, auth-testing, validation-testing, regression] — API test generation. Use when creating integration tests, contract tests, route tests, auth/validation tests, pagination/rate-limit tests, or retrofitting tests onto existing APIs.
- **a11y-audit** [183 lines] [WCAG-2.2, accessibility-audit, violations, compliance-report, color-contrast] — Accessibility audit workflow. Use when auditing existing UI code for WCAG 2.2 A/AA, fixing violations, checking contrast, generating compliance reports, or integrating a11y checks into CI/CD. Not for building accessible UI from scratch.
- **webapp-testing** [54 lines] [cmux, browser, E2E, browser-testing, UI-testing, integration-test] — Browser/E2E testing workflow. Use when doing acceptance testing, debugging frontend behavior in browser, inspecting DOM state, clicking/typing/filling, or verifying UI functionality. Not for unit testing.

## Website Audit

- **audit-website** [469 lines] [SEO, performance, security, technical, health-score, broken-links, site-audit] — Broad website audit. Use when auditing a live website or webapp for SEO, performance, security, content, technical health, broken links, and actionable remediation. Not for source-code review.
- **performance-audit** [361 lines] [Lighthouse, Core-Web-Vitals, LCP, INP, CLS, bundle-size, speed] — Web performance audit. Use when auditing or improving load time, Core Web Vitals, Lighthouse/PageSpeed issues, bundle size, image/font loading, code splitting, and caching. Not for backend CPU/RAM profiling.
- **security-pentest** [194 lines] [pentest, security-audit, OWASP, XSS, SQLi, SSRF, CORS, CSRF, TLS] — External black-box website security testing. Use when pentesting or security-checking live websites for OWASP issues, headers, TLS, DNS/email security, injection vectors, session issues, CORS/CSRF, JS secrets, and WAF behavior. Not for source-code review.

## Research

- **user-insight-synthesis** [479 lines] [user-research, interviews, personas, journey-mapping, usability] — User research synthesis. Use when analyzing interviews, creating personas, mapping user journeys, synthesizing usability findings, or planning user research. Not for marketing customer research.
