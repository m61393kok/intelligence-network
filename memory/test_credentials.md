# Test Credentials

Auth = Emergent Google OAuth (no passwords). Seeded sessions (use as cookie `session_token` on the preview domain, or header `Authorization: Bearer <token>`):

| Role | user_id | email | session_token |
|---|---|---|---|
| Admin (ADMIN_EMAILS) | admin-m61393 | m61393@gmail.com | `test_admin_token` |
| Paying member (Insider monthly, active Stripe sub) | test-pay-user | delivered@resend.dev (Resend test inbox) | `test_pay_token` |
| Free user (no membership) | test-free-user | freetest@example.com | `test_free_token` |

Re-seed via mongosh test_database (collections `users`, `user_sessions`) if expired.

Stripe (test sandbox): card 4242 4242 4242 4242, any future expiry, any CVC.
