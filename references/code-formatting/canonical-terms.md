<!-- 2026-12-30 "Enforce canonical technical term casing across all languages": https://github.com/dmitry-ai/harness/issues/1345 -->  
# Canonical Technical Term Casing

All owned code and structured markup/config files routed through `CodeStylePreToolGate`, `CodeStyleStagedGate`, and `StagedGates` (`.py`, `.php`, `.phtml`, `.js`, `.mjs`, `.cjs`, `.jsx`, `.ts`, `.tsx`, `.java`, `.xml`, `.html`, `.json`, `.less`) MUST spell established technical terms with their canonical mixed-case casing ([CODE-1](../../rules/11-code-formatting.md#code-1), enforced by `code1.canonical_term_casing`).  

## Canonical Terms

1. `DevTools` (never `Devtools`).  
1. `GitHub` (never `Github`).  
1. `GraphQL` (never `GraphQl` or `Graphql`).  
1. `JavaScript` (never `Javascript`).  
1. `MariaDB` (never `Mariadb` or `MariaDb`).  
1. `MySQL` (never `Mysql` or `MySql`).  
1. `OAuth` (never `Oauth`).  
1. `OpenCode` (never `Opencode`).  
1. `PostgreSQL` (never `Postgresql` or `PostgreSql`).  
1. `PowerShell` (never `Powershell`).  
1. `ReCaptcha` or `reCAPTCHA` (never `Recaptcha`).  
1. `TypeScript` (never `Typescript`).  
1. `WebSocket` (never `Websocket`).  
1. `WordPress` (never `Wordpress`).  

## Scope and Exemptions

1. All-lowercase identifiers, file segments, and snake_case tokens (`graphql`, `github_issue`, `etc/graphql/di.xml`) are exempt.  
1. All-UPPERCASE constants (`DF_GRAPHQL_LOG_ALL`, `GITHUB_TOKEN`, `MYSQL_HOST`) are exempt.  
1. External vendor namespaces, modules, and symbols (`Magento\GraphQl\*`, `Magento\DirectoryGraphQl\*`, `Magento\StoreGraphQl\*`, `Magento\GraphQlCache\*`, `Magento\Framework\GraphQl\*`, `Magento_GraphQl`, `Magento\Paypal\*`) are exempt so integration code matches upstream declarations verbatim.  
1. External URLs (`https://...`, `http://...`) and comment blocks are exempt.  
1. Pre-existing legacy files across all supported code and markup/config extensions are protected by lazy `ViolationRatchet` baseline diffing so only newly introduced non-canonical spellings are blocked.  
