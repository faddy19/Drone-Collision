# GDPR Compliance Documentation

## Overview

EurW&B is designed with GDPR compliance as a core requirement. This document outlines the measures implemented to ensure compliance with the EU General Data Protection Regulation.

## Data Processing

### Personal Data Collected
- Email address (account identification)
- Full name (optional, display purposes)
- Password (hashed, never stored plain)
- IP addresses (audit logging)
- Usage data (runs, metrics, artifacts)

### Legal Basis
- **Consent**: Explicit consent required at registration
- **Contract**: Processing necessary for service delivery
- **Legitimate Interest**: Security monitoring, fraud prevention

## Data Subject Rights

### Right to Access (Art. 15)
Users can view all their data through:
- Profile page in the UI
- `/api/v1/admin/export-my-data` endpoint

### Right to Rectification (Art. 16)
Users can update their data:
- Profile settings in the UI
- PATCH `/api/v1/users/me` endpoint

### Right to Erasure (Art. 17)
Users can delete their account:
- Account deletion in settings
- DELETE `/api/v1/users/me` endpoint
- Triggers anonymization + scheduled deletion

### Right to Data Portability (Art. 20)
Users can export their data:
- POST `/api/v1/admin/export-my-data`
- Exports as JSON archive
- Includes runs, metrics, artifacts metadata

### Right to Object (Art. 21)
- Marketing consent is optional
- Users can opt out at any time
- Processing stops immediately

## Technical Measures

### Consent Management
```python
# User model includes:
privacy_consent_at: DateTime  # Timestamp of consent
marketing_consent: Boolean    # Optional marketing consent
```

### Data Retention
- Configurable retention policies per organization
- Automatic cleanup jobs (scheduled)
- Minimum 30-day retention for legal requirements
- Audit logs retained for 2 years (regulatory)

### Data Deletion Process
1. User requests deletion
2. Account marked as deleted
3. PII immediately anonymized
4. Background job schedules full deletion
5. Associated data cleaned up after retention period

### Data Export Format
```json
{
  "user": {
    "id": "uuid",
    "email": "user@example.com",
    "full_name": "User Name",
    "created_at": "2024-01-01T00:00:00Z"
  },
  "organizations": [...],
  "runs": [...],
  "artifacts": [...],
  "audit_logs": [...]
}
```

## Data Residency

### EU Region by Default
- All data stored in `eu-central-1` by default
- Organization-level configuration
- No cross-region transfers without consent

### Self-Hosting
- Full control over data location
- On-premises deployment supported
- No cloud dependencies required

## Audit Trail

### Logged Events
- User authentication (login, logout)
- Data access (who accessed what)
- Data modifications (creates, updates, deletes)
- Agent interactions (prompts, responses)
- Administrative actions

### Audit Log Retention
- 2 years minimum
- Tamper-evident (append-only)
- Exportable for compliance reviews

## Data Protection Impact Assessment (DPIA)

### Assessment Summary
| Aspect | Risk Level | Mitigation |
|--------|------------|------------|
| Data collection | Low | Minimal data, consent required |
| Data storage | Low | Encrypted, EU-hosted |
| Data processing | Low | Purpose-limited |
| Third-party access | Medium | Claude API for agents (optional) |
| Data transfer | Low | EU region, no cross-border |

### Claude API Considerations
When using agent features:
- Prompts may contain run metadata
- No PII sent to Claude API
- Anthropic's GDPR DPA applies
- Feature can be disabled entirely

## Compliance Contacts

- **Data Protection Officer**: [Configure in deployment]
- **Supervisory Authority**: [Your local DPA]
- **Data Breach Notification**: Within 72 hours

## Checklist

- [x] Consent mechanism implemented
- [x] Data export functionality
- [x] Account deletion with anonymization
- [x] Retention policy configuration
- [x] Audit logging
- [x] Data residency controls
- [x] Privacy policy placeholder
- [ ] Cookie consent banner (frontend)
- [ ] DPO contact information
- [ ] Third-party DPA documentation
