# Security Documentation

## Security Checklist

### Authentication & Authorization
- [x] JWT-based authentication with short-lived access tokens
- [x] Refresh token rotation
- [x] Password hashing with bcrypt
- [x] RBAC with role hierarchy (owner > admin > editor > viewer)
- [x] API key support for SDK authentication
- [ ] OIDC/SSO integration (stubbed)
- [ ] MFA support (not implemented)

### Data Protection
- [x] HTTPS/TLS in transit (configure in deployment)
- [x] Encryption at rest (database/storage provider level)
- [x] Input validation with Pydantic
- [x] SQL injection protection (SQLAlchemy ORM)
- [x] XSS protection (React escaping)
- [ ] Secrets management (env vars, consider Vault)

### GDPR Compliance
- [x] Privacy consent tracking
- [x] Data export endpoint (right to portability)
- [x] Account deletion (right to be forgotten)
- [x] Retention policy configuration
- [x] Data region configuration
- [x] Audit logging

### Audit & Monitoring
- [x] Audit logs for all significant actions
- [x] Agent execution logging (prompts, responses, tool calls)
- [x] Structured logging with request IDs
- [ ] OpenTelemetry integration (basic setup)
- [ ] Security event alerting

### Infrastructure
- [x] Non-root container users
- [x] Health check endpoints
- [ ] Rate limiting (not implemented)
- [ ] WAF/DDoS protection (deployment level)
- [ ] Network policies (k8s deployment)

## Threat Model

### Assets
1. User credentials (email, password hash)
2. Experiment data (runs, metrics, configs)
3. Artifacts (models, datasets)
4. API keys and tokens

### Threats

| Threat | Mitigation |
|--------|------------|
| Credential theft | Bcrypt hashing, short-lived JWTs |
| Session hijacking | Refresh token rotation, secure cookies |
| SQL injection | ORM usage, parameterized queries |
| XSS | React escaping, CSP headers |
| CSRF | SameSite cookies, token validation |
| Data exfiltration | RBAC, audit logging |
| Insider threat | Role separation, audit logs |
| API abuse | Rate limiting (TODO), authentication |

### Risk Assessment

| Risk | Likelihood | Impact | Priority |
|------|------------|--------|----------|
| Credential breach | Medium | High | P1 |
| Data leak via API | Low | High | P1 |
| Privilege escalation | Low | High | P1 |
| DoS attack | Medium | Medium | P2 |
| Agent prompt injection | Low | Medium | P2 |

## Security Headers

Configure these headers in your reverse proxy:

```nginx
add_header X-Frame-Options "SAMEORIGIN" always;
add_header X-Content-Type-Options "nosniff" always;
add_header X-XSS-Protection "1; mode=block" always;
add_header Referrer-Policy "strict-origin-when-cross-origin" always;
add_header Content-Security-Policy "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline';" always;
```

## Incident Response

1. **Detection**: Monitor audit logs and error rates
2. **Containment**: Disable compromised accounts/tokens
3. **Investigation**: Review audit logs, agent logs
4. **Recovery**: Rotate secrets, notify affected users
5. **Post-mortem**: Document and improve

## Compliance

### GDPR
- Data processing records maintained
- User consent tracked
- Data portability implemented
- Right to deletion implemented
- Data retention configurable

### SOC 2 (Preparation)
- [ ] Access controls documented
- [ ] Change management process
- [ ] Incident response plan
- [ ] Backup and recovery tested
- [ ] Security training
