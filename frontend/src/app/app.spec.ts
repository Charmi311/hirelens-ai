import { Component } from '@angular/core';
import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { Router, provideRouter } from '@angular/router';
import { environment } from '../environments/environment';
import { App } from './app';
import { authGuard, guestGuard } from './core/guards/auth.guard';
import { AuthService } from './core/services/auth.service';
import { LoginComponent } from './features/auth/login.component';

@Component({ standalone: true, template: '<p>Dashboard Page</p>' })
class DummyDashboardComponent {}

describe('App & LoginComponent', () => {
  beforeEach(async () => {
    localStorage.clear();
    await TestBed.configureTestingModule({
      imports: [App, LoginComponent, DummyDashboardComponent],
      providers: [
        provideRouter([
          { path: 'login', component: LoginComponent, canActivate: [guestGuard] },
          { path: 'dashboard', component: DummyDashboardComponent, canActivate: [authGuard] },
        ]),
        provideHttpClient(),
        provideHttpClientTesting(),
      ],
    }).compileComponents();
  });

  afterEach(() => {
    localStorage.clear();
  });

  it('should create the root app component', () => {
    const fixture = TestBed.createComponent(App);
    expect(fixture.componentInstance).toBeTruthy();
  });

  it('should render minimal login form with validation', () => {
    const fixture = TestBed.createComponent(LoginComponent);
    fixture.detectChanges();
    const compiled = fixture.nativeElement as HTMLElement;
    expect(compiled.querySelector('h1')?.textContent).toContain('Sign in to your account');
    const submitButton = compiled.querySelector('button[type="submit"]') as HTMLButtonElement;
    expect(submitButton.disabled).toBe(true);
  });

  it('should navigate from /login to /dashboard after HTTP 200 login without bouncing back to /login', async () => {
    const router = TestBed.inject(Router);
    const authService = TestBed.inject(AuthService);
    const httpMock = TestBed.inject(HttpTestingController);

    // Unauthenticated access to /dashboard must redirect to /login and evaluate isAuthenticated() first.
    await router.navigate(['/dashboard']);
    expect(router.url).toBe('/login');
    expect(authService.isAuthenticated()).toBe(false);

    const fixture = TestBed.createComponent(LoginComponent);
    fixture.detectChanges();

    (fixture.componentInstance as unknown as {
      form: { setValue: (v: { email: string; password: string }) => void };
      onSubmit: () => void;
    }).form.setValue({ email: 'charmi@dau.ac.in', password: 'StrongPassword123!' });
    (fixture.componentInstance as unknown as { onSubmit: () => void }).onSubmit();

    const loginReq = httpMock.expectOne(`${environment.apiUrl}/auth/login`);
    expect(loginReq.request.method).toBe('POST');
    loginReq.flush({
      access_token: 'jwt-access-1',
      refresh_token: 'jwt-refresh-1',
      token_type: 'bearer',
      expires_in: 1800,
      user: {
        id: 'u-1',
        email: 'charmi@dau.ac.in',
        role: 'student',
        is_active: true,
        created_at: '2026-12-21T00:00:00Z',
        profile: null,
      },
    });

    await fixture.whenStable();

    expect(authService.isAuthenticated()).toBe(true);
    expect(router.url).toBe('/dashboard');

    // Authenticated visit to /login should redirect to /dashboard instead of showing login.
    await router.navigate(['/login']);
    expect(router.url).toBe('/dashboard');

    httpMock.verify();
  });
});
