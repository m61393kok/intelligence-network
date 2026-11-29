# Test Credentials

Auth = Emergent Google OAuth (no passwords). For testing, a seeded session exists:
- user_id: test-pay-user, email: paytest@example.com
- session_token: `test_pay_token` (use as cookie `session_token` on the preview domain, or header `Authorization: Bearer test_pay_token`)
- Re-seed via mongosh test_database (collections `users`, `user_sessions`) if expired.

Stripe (test sandbox): card 4242 4242 4242 4242, any future expiry, any CVC.
