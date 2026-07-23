# Security policy

Please report vulnerabilities privately through GitHub's security-advisory feature rather than a
public issue. Include affected versions, reproduction steps, and impact when possible.

Rollout Doctor treats SQLite and JSON recordings as untrusted input. Reports escape recorded text
before embedding it in HTML, databases are opened read-only, and the tool does not execute code or
follow network references from a recording. Avoid publishing generated reports if their metadata,
paths, failure details, or linked artifacts contain sensitive information.
