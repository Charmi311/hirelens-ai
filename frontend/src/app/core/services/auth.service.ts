import { HttpClient } from '@angular/common/http';
import { Injectable, computed, inject, signal } from '@angular/core';
import { Router } from '@angular/router';
import { Observable, catchError, finalize, map, of, shareReplay, tap, throwError } from 'rxjs';
import { environment } from '../../../environments/environment';
import {
  LoginRequest,
  ProfileUpdateRequest,
  RegisterRequest,
  TokenPairResponse,
  UserOut,
} from '../models/auth.models';

const ACCESS_TOKEN_KEY = 'hirelens_access_token';
const REFRESH_TOKEN_KEY = 'hirelens_refresh_token';

@Injectable({ providedIn: 'root' })
export class AuthService {
  private readonly http = inject(HttpClient);
  private readonly router = inject(Router);
  private readonly baseUrl = `${environment.apiUrl}/auth`;

  private readonly _user = signal<UserOut | null>(null);
  private readonly _initialized = signal<boolean>(false);
  private readonly _accessToken = signal<string | null>(localStorage.getItem(ACCESS_TOKEN_KEY));
  private refreshInFlight$: Observable<TokenPairResponse> | null = null;

  readonly user = this._user.asReadonly();
  readonly initialized = this._initialized.asReadonly();
  readonly isAuthenticated = computed(() => Boolean(this._accessToken()));

  getAccessToken(): string | null {
    return localStorage.getItem(ACCESS_TOKEN_KEY);
  }

  getRefreshToken(): string | null {
    return localStorage.getItem(REFRESH_TOKEN_KEY);
  }

  initSession(): Observable<UserOut | null> {
    if (!this.getAccessToken()) {
      this._initialized.set(true);
      return of(null);
    }
    return this.fetchMe().pipe(
      catchError(() => {
        this.clearSession();
        return of(null);
      }),
      finalize(() => this._initialized.set(true)),
    );
  }

  register(payload: RegisterRequest): Observable<TokenPairResponse> {
    return this.http
      .post<TokenPairResponse>(`${this.baseUrl}/register`, payload)
      .pipe(tap((res) => this.persistSession(res)));
  }

  login(payload: LoginRequest): Observable<TokenPairResponse> {
    return this.http
      .post<TokenPairResponse>(`${this.baseUrl}/login`, payload)
      .pipe(tap((res) => this.persistSession(res)));
  }

  refreshToken(): Observable<TokenPairResponse> {
    const refreshToken = this.getRefreshToken();
    if (!refreshToken) {
      this.clearSession();
      return throwError(() => new Error('No refresh token available.'));
    }
    if (!this.refreshInFlight$) {
      this.refreshInFlight$ = this.http
        .post<TokenPairResponse>(`${this.baseUrl}/refresh`, {
          refresh_token: refreshToken,
        })
        .pipe(
          tap((res) => this.persistSession(res)),
          catchError((err) => {
            this.clearSession();
            return throwError(() => err);
          }),
          finalize(() => {
            this.refreshInFlight$ = null;
          }),
          shareReplay(1),
        );
    }
    return this.refreshInFlight$;
  }

  logout(): Observable<void> {
    const refreshToken = this.getRefreshToken();
    const hasAccess = Boolean(this.getAccessToken());
    if (!hasAccess) {
      this.clearSession();
      void this.router.navigate(['/login']);
      return of(void 0);
    }
    return this.http
      .post<{ message: string }>(`${this.baseUrl}/logout`, {
        refresh_token: refreshToken,
      })
      .pipe(
        map(() => void 0),
        catchError(() => of(void 0)),
        finalize(() => {
          this.clearSession();
          void this.router.navigate(['/login']);
        }),
      );
  }

  fetchMe(): Observable<UserOut> {
    return this.http
      .get<UserOut>(`${this.baseUrl}/me`)
      .pipe(tap((user) => this._user.set(user)));
  }

  updateProfile(payload: ProfileUpdateRequest): Observable<UserOut> {
    return this.http
      .put<UserOut>(`${this.baseUrl}/profile`, payload)
      .pipe(tap((user) => this._user.set(user)));
  }

  clearSession(): void {
    localStorage.removeItem(ACCESS_TOKEN_KEY);
    localStorage.removeItem(REFRESH_TOKEN_KEY);
    this._accessToken.set(null);
    this._user.set(null);
  }

  private persistSession(response: TokenPairResponse): void {
    localStorage.setItem(ACCESS_TOKEN_KEY, response.access_token);
    localStorage.setItem(REFRESH_TOKEN_KEY, response.refresh_token);
    this._accessToken.set(response.access_token);
    this._user.set(response.user);
    this._initialized.set(true);
  }
}
