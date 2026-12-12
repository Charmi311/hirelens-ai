export interface UserProfileOut {
  id: string;
  full_name: string;
  university: string | null;
  degree: string | null;
  graduation_year: number | null;
  target_role: string | null;
  experience_level: string;
  bio: string | null;
  updated_at: string;
}

export interface UserOut {
  id: string;
  email: string;
  role: string;
  is_active: boolean;
  created_at: string;
  profile: UserProfileOut | null;
}

export interface TokenPairResponse {
  access_token: string;
  refresh_token: string;
  token_type: string;
  expires_in: number;
  user: UserOut;
}

export interface LoginRequest {
  email: string;
  password: string;
}

export interface RegisterRequest {
  email: string;
  password: string;
  full_name: string;
  university?: string | null;
  degree?: string | null;
  graduation_year?: number | null;
  target_role?: string | null;
}

export interface ProfileUpdateRequest {
  full_name?: string | null;
  university?: string | null;
  degree?: string | null;
  graduation_year?: number | null;
  target_role?: string | null;
  experience_level?: string | null;
  bio?: string | null;
}

export interface HealthResponse {
  status: string;
  app_name: string;
  environment: string;
  database: string;
  external_mode: string;
  integrations: Record<string, string>;
}
