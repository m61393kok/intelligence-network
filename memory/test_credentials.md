# Test Credentials

Auth = Emergent-managed Clerk, email + password (preview uses Clerk's development instance). No Emergent/Google redirect, no session_token table.

| Role | Clerk test email | Password | Linked app user_id |
|---|---|---|---|
| Admin (owner email m61393@gmail.com is in ADMIN_EMAILS; preview DB links this Clerk test user to it via users.clerk_id) | admin+clerk_test@example.com | Test-pass-12345! | admin-m61393 |
| Paying member (Insider monthly, active Stripe sub) | pay+clerk_test@example.com | Test-pass-12345! | test-pay-user (email delivered@resend.dev) |
| Free user (auto-linked by verified email) | freetest@example.com | Test-pass-12345! | test-free-user |
| New member | member+clerk_test@example.com | Test-pass-12345! | created on first sign-in |

Browser sign-in: type email + password on /sign-in; if Clerk asks for a code, it is 424242.
API: get a session JWT with the Clerk dev secret key (see /app/auth_testing.md, script /tmp/clerk_tok.py <email>) and send `Authorization: Bearer <jwt>`.
Old tokens test_admin_token / test_pay_token / test_free_token NO LONGER WORK (user_sessions cleared).

Stripe (test sandbox): card 4242 4242 4242 4242, any future expiry, any CVC.
