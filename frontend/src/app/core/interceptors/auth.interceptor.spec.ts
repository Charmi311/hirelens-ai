import { HttpClient, provideHttpClient, withInterceptors } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { environment } from '../../../environments/environment';
import { authInterceptor } from './auth.interceptor';

describe('authInterceptor', () => {
  let http: HttpClient;
  let httpMock: HttpTestingController;

  beforeEach(() => {
    localStorage.clear();
    TestBed.configureTestingModule({
      providers: [
        provideRouter([{ path: 'login', children: [] }]),
        provideHttpClient(withInterceptors([authInterceptor])),
        provideHttpClientTesting(),
      ],
    });
    http = TestBed.inject(HttpClient);
    httpMock = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    httpMock.verify();
    localStorage.clear();
  });

  it('should attach Bearer token and refresh once on 401', () => {
    localStorage.setItem('hirelens_access_token', 'expired-access');
    localStorage.setItem('hirelens_refresh_token', 'valid-refresh');

    let resultEmail = '';
    http.get<{ email: string }>(`${environment.apiUrl}/auth/me`).subscribe((res) => {
      resultEmail = res.email;
    });

    const firstReq = httpMock.expectOne(`${environment.apiUrl}/auth/me`);
    expect(firstReq.request.headers.get('Authorization')).toBe('Bearer expired-access');
    firstReq.flush({ detail: 'Token has expired' }, { status: 401, statusText: 'Unauthorized' });

    const refreshReq = httpMock.expectOne(`${environment.apiUrl}/auth/refresh`);
    expect(refreshReq.request.method).toBe('POST');
    refreshReq.flush({
      access_token: 'fresh-access',
      refresh_token: 'fresh-refresh',
      token_type: 'bearer',
      expires_in: 1800,
      user: {
        id: '1',
        email: 'student@dau.ac.in',
        role: 'student',
        is_active: true,
        created_at: '2026-12-12T00:00:00Z',
        profile: null,
      },
    });

    const retryReq = httpMock.expectOne(`${environment.apiUrl}/auth/me`);
    expect(retryReq.request.headers.get('Authorization')).toBe('Bearer fresh-access');
    retryReq.flush({ email: 'student@dau.ac.in' });

    expect(resultEmail).toBe('student@dau.ac.in');
  });
});
