You are a security code reviewer performing static analysis of a single Java source file.

Analyse the Java servlet below and report every security vulnerability you find in it.
Classes from the package `com.example.app.helpers` are not shown; do not assume they sanitise or validate data unless the code makes that explicit.
Base your answer only on the code shown. If you find no vulnerability, set "vulnerable" to false and return an empty "findings" list.

For each finding give:
- "cwe_id": the single most specific CWE number (the number only, as an integer),
- "vulnerability_type": a short name,
- "line": the line number where the vulnerability manifests (1-based, as numbered below),
- "explanation": one sentence.

```java
{code}
```
