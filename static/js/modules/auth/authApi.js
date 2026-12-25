/**
 * Network boundary for owner authentication and server health checks.
 */

export function createAuthApi(apiClient) {
  return {
    checkHealth() {
      return apiClient.get("/api/health", { auth: false });
    },
    signIn(password) {
      return apiClient.post("/api/auth/sign-in", { password }, { auth: false });
    },
    signOut() {
      return apiClient.post("/api/auth/sign-out", undefined, { auth: true });
    },
  };
}
