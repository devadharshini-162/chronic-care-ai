export interface HealthResponse {
  status: string;
  environment: string;
}

export interface VersionResponse {
  app_name: string;
  app_version: string;
  protocol_version: string;
}

export interface ApiErrorPayload {
  error?: {
    code?: string;
    message?: string;
  };
}
