import { CommonModule } from '@angular/common';
import { HttpErrorResponse } from '@angular/common/http';
import { Component, inject, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { Router, RouterLink } from '@angular/router';
import { AuthService } from '../../core/services/auth.service';

@Component({
  selector: 'app-register',
  standalone: true,
  imports: [CommonModule, ReactiveFormsModule, RouterLink],
  template: `
    <div class="min-h-screen bg-[#F9FAFB] flex items-center justify-center px-4 py-10">
      <div class="w-full max-w-[440px] bg-white border border-[#E5E7EB] rounded-lg p-7">
        <div class="mb-6">
          <div class="flex items-center gap-2 mb-4">
            <span class="w-6 h-6 rounded bg-[#4F46E5] text-white flex items-center justify-center text-xs font-semibold">
              H
            </span>
            <span class="text-sm font-semibold text-[#111827] tracking-tight">HireLens AI</span>
          </div>
          <h1 class="text-lg font-semibold text-[#111827] tracking-tight">Create student account</h1>
          <p class="mt-1 text-xs text-[#6B7280]">
            Set up your academic profile to start tracking placement readiness.
          </p>
        </div>

        @if (errorMessage()) {
          <div class="mb-4 px-3 py-2.5 rounded-md border border-[#FECACA] bg-[#FEF2F2] text-xs text-[#DC2626]">
            {{ errorMessage() }}
          </div>
        }

        <form [formGroup]="form" (ngSubmit)="onSubmit()" class="space-y-3.5">
          <div>
            <label for="full_name" class="block text-xs font-medium text-[#374151] mb-1">
              Full name
            </label>
            <input
              id="full_name"
              type="text"
              formControlName="full_name"
              placeholder="Charmi Kumbhani"
              class="w-full px-3 py-2 text-sm bg-white border border-[#E5E7EB] rounded-md text-[#111827] placeholder-[#9CA3AF] focus:outline-none focus:border-[#4F46E5] focus:ring-1 focus:ring-[#4F46E5]"
            />
          </div>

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
              Password (minimum 8 characters)
            </label>
            <input
              id="password"
              type="password"
              formControlName="password"
              autocomplete="new-password"
              placeholder="Create a strong password"
              class="w-full px-3 py-2 text-sm bg-white border border-[#E5E7EB] rounded-md text-[#111827] placeholder-[#9CA3AF] focus:outline-none focus:border-[#4F46E5] focus:ring-1 focus:ring-[#4F46E5]"
            />
          </div>

          <div class="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div>
              <label for="university" class="block text-xs font-medium text-[#374151] mb-1">
                University
              </label>
              <input
                id="university"
                type="text"
                formControlName="university"
                placeholder="Dhirubhai Ambani University"
                class="w-full px-3 py-2 text-sm bg-white border border-[#E5E7EB] rounded-md text-[#111827] placeholder-[#9CA3AF] focus:outline-none focus:border-[#4F46E5] focus:ring-1 focus:ring-[#4F46E5]"
              />
            </div>

            <div>
              <label for="degree" class="block text-xs font-medium text-[#374151] mb-1">
                Degree
              </label>
              <input
                id="degree"
                type="text"
                formControlName="degree"
                placeholder="MScIT"
                class="w-full px-3 py-2 text-sm bg-white border border-[#E5E7EB] rounded-md text-[#111827] placeholder-[#9CA3AF] focus:outline-none focus:border-[#4F46E5] focus:ring-1 focus:ring-[#4F46E5]"
              />
            </div>
          </div>

          <div class="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div>
              <label for="graduation_year" class="block text-xs font-medium text-[#374151] mb-1">
                Graduation year
              </label>
              <input
                id="graduation_year"
                type="number"
                formControlName="graduation_year"
                placeholder="2027"
                class="w-full px-3 py-2 text-sm bg-white border border-[#E5E7EB] rounded-md text-[#111827] placeholder-[#9CA3AF] focus:outline-none focus:border-[#4F46E5] focus:ring-1 focus:ring-[#4F46E5]"
              />
            </div>

            <div>
              <label for="target_role" class="block text-xs font-medium text-[#374151] mb-1">
                Target role
              </label>
              <input
                id="target_role"
                type="text"
                formControlName="target_role"
                placeholder="AI/ML Engineer"
                class="w-full px-3 py-2 text-sm bg-white border border-[#E5E7EB] rounded-md text-[#111827] placeholder-[#9CA3AF] focus:outline-none focus:border-[#4F46E5] focus:ring-1 focus:ring-[#4F46E5]"
              />
            </div>
          </div>

          <button
            type="submit"
            [disabled]="submitting() || form.invalid"
            class="w-full py-2 px-3 rounded-md text-sm font-medium text-white bg-[#4F46E5] hover:bg-[#4338CA] disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
          >
            {{ submitting() ? 'Creating account...' : 'Create account' }}
          </button>
        </form>

        <p class="mt-5 pt-4 border-t border-[#E5E7EB] text-xs text-[#6B7280] text-center">
          Already have an account?
          <a routerLink="/login" class="text-[#4F46E5] hover:underline font-medium">Sign in</a>
        </p>
      </div>
    </div>
  `,
})
export class RegisterComponent {
  private readonly fb = inject(FormBuilder);
  private readonly authService = inject(AuthService);
  private readonly router = inject(Router);

  protected readonly submitting = signal(false);
  protected readonly errorMessage = signal<string | null>(null);

  protected readonly form = this.fb.group({
    full_name: ['', [Validators.required, Validators.minLength(2)]],
    email: ['', [Validators.required, Validators.email]],
    password: ['', [Validators.required, Validators.minLength(8)]],
    university: [''],
    degree: [''],
    graduation_year: [null as number | null],
    target_role: [''],
  });

  protected onSubmit(): void {
    if (this.form.invalid || this.submitting()) return;

    this.submitting.set(true);
    this.errorMessage.set(null);

    const raw = this.form.getRawValue();
    this.authService
      .register({
        full_name: raw.full_name ?? '',
        email: raw.email ?? '',
        password: raw.password ?? '',
        university: raw.university?.trim() || null,
        degree: raw.degree?.trim() || null,
        graduation_year: raw.graduation_year ? Number(raw.graduation_year) : null,
        target_role: raw.target_role?.trim() || null,
      })
      .subscribe({
        next: () => {
          this.submitting.set(false);
          void this.router.navigate(['/dashboard']);
        },
        error: (err: unknown) => {
          this.submitting.set(false);
          if (err instanceof HttpErrorResponse) {
            const detail = (err.error as { detail?: string } | null)?.detail;
            this.errorMessage.set(detail ?? 'Registration failed. Please check your details.');
          } else {
            this.errorMessage.set('Unable to reach the registration service.');
          }
        },
      });
  }
}
