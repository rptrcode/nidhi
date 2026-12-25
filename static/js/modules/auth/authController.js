/**
 * Coordinates owner sign-in, session teardown, and auth view state.
 */

export function createAuthController({ authApi, authView, apiClient, onSignedIn, onSignedOut }) {
  function showSignIn({ error = "", notice = "" } = {}) {
    authView.render({ busy: false, error, notice }, { onSubmit: handleSubmit });
  }

  async function handleSubmit(password) {
    const trimmed = String(password ?? "");
    if (!trimmed.trim()) {
      authView.render(
        { busy: false, error: "Enter your owner password to continue." },
        { onSubmit: handleSubmit },
      );
      return;
    }

    authView.render({ busy: true }, { onSubmit: handleSubmit });
    try {
      const session = await authApi.signIn(trimmed);
      apiClient.setToken(session.access_token);
      await onSignedIn();
    } catch (err) {
      authView.render(
        { busy: false, error: err?.message || "Sign-in failed." },
        { onSubmit: handleSubmit },
      );
    }
  }

  async function signOut() {
    try {
      if (apiClient.getToken()) {
        await authApi.signOut();
      }
    } catch {
      // Clear local session even if the server already revoked or timed out the token.
    } finally {
      apiClient.clearToken();
      onSignedOut("Signed out.");
    }
  }

  return { showSignIn, signOut };
}
