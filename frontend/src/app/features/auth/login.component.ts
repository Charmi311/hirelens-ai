import { CommonModule } from '@angular/common';
import { HttpErrorResponse } from '@angular/common/http';
import { Component, inject, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { Router, RouterLink } from '@angular/router';
import { AuthService } from '../../core/services/auth.service';

@Component({
  selector: 'app-login',
  standalone: true,
  imports: [CommonModule, ReactiveFormsModule, RouterLink],
  template: `
    <div class="min-h-screen bg-[#F9FAFB] flex items-center justify-center px-4 py-12">
      <div class="w-full max-w-[380px] bg-white border border-[#E5E7EB] rounded-lg p-7">
        <div class="mb-6">
          <div class="flex items-center gap-2 mb-4">
            <span class="w-6 h-6 rounded bg-[#4F46E5] text-white flex items-center justify-center text-xs font-semibold">
              H
            </span>
            <span class="text-sm font-semibold text-[#111827] tracking-tight">HireLens AI</span>
          </div>
          <h1 class="text-lg font-semibold text-[#111827] tracking-tight">Sign in to your account</h1>
          <p class="mt-1 text-xs text-[#6B7280]">
            Access your placement workspace and saved progress.
          </p>
        </div>

        @if (errorMessage()) {
          <div class="mb-4 px-3 py-2.5 rounded-md border border-[#FECACA] bg-[#FEF2F2] text-xs text-[#DC2626]">
            {{ errorMessage() }}
          </div>
        }

        <form [formGroup]="form" (ngSubmit)="onSubmit()" class="space-y-4">
          <div>
            <label for="email" class="block text-xs font-medium text-[#374151] mb-1">
              Email address
            </label>
            <input
              id="email"
              type="email"
              formControlName="email"
              autocomplete="email"
              placeholder="student@dau.ac.in"
              class="w-full px-3 py-2 text-sm bg-white border border-[#E5E7EB] rounded-md text-[#111827] placeholder-[#9CA3AF] focus:outline-none focus:border-[#4F46E5] focus:ring-1 focus:ring-[#4F46E5]"
            />
          </div>

          <div>
            <label for="password" class="block text-xs font-medium text-[#374151] mb-1">
              Password
            </label>
            <input
              id="password"
              type="password"
              formControlName="password"
              autocomplete="current-password"
              placeholder="Enter your password"
              class="w-full px-3 py-2 text-sm bg-white border border-[#E5E7EB] rounded-md text-[#111827] placeholder-[#9CA3AF] focus:outline-none focus:border-[#4F46E5] focus:ring-1 focus:ring-[#4F46E5]"
            />
          </div>

          <button
            type="submit"
            [disabled]="submitting() || form.invalid"
            class="w-full py-2 px-3 rounded-md text-sm font-medium text-white bg-[#4F46E5] hover:bg-[#4338CA] disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
          >
            {{ submitting() ? 'Signing in...' : 'Sign in' }}
          </button>
        </form>

        <p class="mt-5 pt-4 border-t border-[#E5E7EB] text-xs text-[#6B7280] text-center">
          New to HireLens AI?
          <a routerLink="/register" class="text-[#4F46E5] hover:underline font-medium">
            Create a student account
          </a>
        </p>
      </div>
    </div>
  `,
})
export class LoginComponent {
  private readonly fb = inject(FormBuilder);
  private readonly authService = inject(AuthService);
  private readonly router = inject(Router);

  protected readonly submitting = signal(false);
  protected readonly errorMessage = signal<string | null>(null);

  protected readonly form = this.fb.nonNullable.group({
    email: ['', [Validators.required, Validators.email]],
    password: ['', [Validators.required, Validators.minLength(1)]],
  });

  protected onSubmit(): void {
    if (this.form.invalid || this.submitting()) return;

    this.submitting.set(true);
    this.errorMessage.set(null);

    this.authService.login(this.form.getRawValue()).subscribe({
      next: () => {
        this.submitting.set(false);
        void this.router.navigate(['/dashboard']);
      },
      error: (err: unknown) => {
        this.submitting.set(false);
        if (err instanceof HttpErrorResponse) {
          const detail = (err.error as { detail?: string } | null)?.detail;
          this.errorMessage.set(detail ?? 'Unable to sign in. Please verify your credentials.');
        } else {
          this.errorMessage.set('Unable to reach the authentication service.');
        }
      },
    });
  }
}
