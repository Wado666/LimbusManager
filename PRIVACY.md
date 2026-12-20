# Privacy Policy — LimbusManager

**Effective Date:** December 20, 2026  
**Project Repository:** https://github.com/Wado666/LimbusManager

## 1. Overview
LimbusManager is a desktop companion application (.NET WinForms + Entity Framework Core) for browsing Limbus Company game/bot Wikipedia data and managing the associated Discord Bot.

## 2. Google User Data Accessed
When you explicitly authorize Google Sign-In or Gmail OAuth 2.0 inside LimbusManager, the application requests only the minimum scopes needed:
- **`openid`, `email`, `profile`**: Reads your verified Google email address and display name to match your account during Google Sign-In.
- **`https://www.googleapis.com/auth/gmail.send`** *(optional, Admin-only)*: Used solely to send 6-digit one-time password (OTP) reset emails when a user submits a "Forgot Password" request.

## 3. How Data Is Stored and Protected
- LimbusManager does **not** run third-party advertising, analytics, or external tracking servers.
- OAuth refresh tokens, SMTP App Passwords, and remembered local credentials are encrypted on the user's Windows machine using **Windows DPAPI (`CurrentUser` scope)** and stored locally only on that device.
- Public Wiki bundles (`wiki_bundle.json`) explicitly exclude user accounts, password hashes, emails, and credentials.

## 4. Data Sharing & Retention
- Google user data is never sold, rented, or transferred to third parties.
- Administrators and users can revoke access at any time via the in-app **Disconnect OAuth** button or from their Google Account security settings: https://myaccount.google.com/permissions.

## 5. Contact
For questions or deletion requests, please open an issue at https://github.com/Wado666/LimbusManager/issues.
