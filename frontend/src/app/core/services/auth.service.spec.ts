import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { environment } from '../../../environments/environment';
import { TokenPairResponse } from '../models/auth.models';
import { AuthService } from './auth.service';

describe('AuthService', () => {
  let service: AuthService;
  let httpMock: HttpTestingController;

  const mockTokenResponse: TokenPairResponse = {
    access_token: 'access-123',
    refresh_token: 'refresh-456',
    token_type: 'bearer',
    expires_in: 1800,
    user: {
      id: 'user-1',
      email: 'student@dau.ac.in',
      role: 'student',
      is_active: true,
      created_at: '2026-12-12T00:00:00Z',
      profile: {
        id: 'prof-1',
        full_name: 'Charmi Kumbhani',
        university: 'Dhirubhai Ambani University',
        degree: 'MScIT',
        graduation_year: 2027,
        target_role: 'AI/ML Engineer',
        experience_level: 'fresher',
        bio: null,
        updated_at: '2026-12-12T00:00:00Z',
      },
    },
  };

  beforeEach(() => {
    localStorage.clear();
    TestBed.configureTestingModule({
      providers: [
        provideRouter([{ path: 'login', children: [] }]),
        provideHttpClient(),
        provideHttpClientTesting(),
      ],
    });
    service = TestBed.inject(AuthService);
    httpMock = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    httpMock.verify();
    localStorage.clear();
  });

  it('should persist tokens, user state, and reactive isAuthenticated on login', () => {
    expect(service.isAuthenticated()).toBe(false);

    service.login({ email: 'student@dau.ac.in', password: 'Password@2026' }).subscribe((res) => {
      expect(res.access_token).toBe('access-123');
    });

    const req = httpMock.expectOne(`${environment.apiUrl}/auth/login`);
    expect(req.request.method).toBe('POST');
    req.flush(mockTokenResponse);

    expect(service.getAccessToken()).toBe('access-123');
    expect(service.getRefreshToken()).toBe('refresh-456');
    expect(service.isAuthenticated()).toBe(true);
    expect(service.user()?.email).toBe('student@dau.ac.in');
  });

  it('should reactively update isAuthenticated to true on registration', () => {
    expect(service.isAuthenticated()).toBe(false);

    service
      .register({
        email: 'student@dau.ac.in',
        password: 'Password@2026',
        full_name: 'Charmi Kumbhani',
      })
      .subscribe((res) => {
        expect(res.access_token).toBe('access-123');
      });

    const req = httpMock.expectOne(`${environment.apiUrl}/auth/register`);
    expect(req.request.method).toBe('POST');
    req.flush(mockTokenResponse);

    expect(service.isAuthenticated()).toBe(true);
    expect(service.getAccessToken()).toBe('access-123');
    expect(service.user()?.email).toBe('student@dau.ac.in');
  });

  it('should call backend logout, clear local session, and flip isAuthenticated to false', () => {
    service.login({ email: 'student@dau.ac.in', password: 'Password@2026' }).subscribe();
    httpMock.expectOne(`${environment.apiUrl}/auth/login`).flush(mockTokenResponse);
    expect(service.isAuthenticated()).toBe(true);

    service.logout().subscribe();

    const req = httpMock.expectOne(`${environment.apiUrl}/auth/logout`);
    expect(req.request.method).toBe('POST');
    expect(req.request.body).toEqual({ refresh_token: 'refresh-456' });
    req.flush({ message: 'Signed out' });

    expect(service.getAccessToken()).toBeNull();
    expect(service.getRefreshToken()).toBeNull();
    expect(service.isAuthenticated()).toBe(false);
    expect(service.user()).toBeNull();
  });
});
