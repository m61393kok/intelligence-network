# Auth testing (Emergent-managed Clerk, email + password)

- Preview = Clerk development instance. Bot protection blocks automated SIGN-UP (expected). Password SIGN-IN works: type email + password on /sign-in; if Clerk asks for a code, enter 424242.
- API tokens: `python3 /app/backend/tests/clerk_token.py <clerk test email>` prints a 10-minute session JWT (uses CLERK_SECRET_KEY from env/backend .env; never print the key). Send `Authorization: Bearer <jwt>`. Calls to api.clerk.com need a User-Agent header. Use curl (not Python urllib) against the preview URL.
- Users: see /app/memory/test_credentials.md. Existing app users are linked by verified email (users.clerk_id). New Clerk users get a fresh users doc on first /api/auth/me.
- UI sign-in shortcut (Playwright): open <preview>/sign-in, wait for window.Clerk?.loaded, create a sign-in ticket via Clerk Backend API POST /sign_in_tokens {user_id, expires_in_seconds:600}, then in page: `const si = await window.Clerk.client.signIn.create({strategy:'ticket', ticket}); await window.Clerk.setActive({session: si.createdSessionId});`
- Verify: protected API 401 without token, 200 with; old test_*_token values return 401; signed-out visit to a protected page goes to /sign-in?next=<page> and after sign-in returns there; sign-out returns to /.
