import { CommonModule } from '@angular/common';
import { HttpErrorResponse } from '@angular/common/http';
import { Component, OnInit, inject, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { AuthService } from '../../core/services/auth.service';

@Component({
  selector: 'app-profile',
  standalone: true,
  imports: [CommonModule, ReactiveFormsModule],
  template: `
    <div class="max-w-[680px] space-y-6">
      <div>
        <h1 class="text-xl font-semibold text-[#111827] tracking-tight">Student Profile</h1>
        <p class="mt-0.5 text-xs text-[#6B7280]">
          Saved directly to PostgreSQL via PUT /api/v1/auth/profile.
        </p>
      </div>

      <div class="bg-white border border-[#E5E7EB] rounded-lg p-6">
        @if (successMessage()) {
          <div class="mb-4 px-3 py-2 rounded-md border border-[#A7F3D0] bg-[#ECFDF5] text-xs text-[#059669]">
            {{ successMessage() }}
          </div>
        }
        @if (errorMessage()) {
          <div class="mb-4 px-3 py-2 rounded-md border border-[#FECACA] bg-[#FEF2F2] text-xs text-[#DC2626]">
            {{ errorMessage() }}
          </div>
        }

        <form [formGroup]="form" (ngSubmit)="onSave()" class="space-y-4">
          <div class="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label for="full_name" class="block text-xs font-medium text-[#374151] mb-1">
                Full name
              </label>
              <input
                id="full_name"
                type="text"
                formControlName="full_name"
                class="w-full px-3 py-2 text-sm bg-white border border-[#E5E7EB] rounded-md focus:outline-none focus:border-[#4F46E5] focus:ring-1 focus:ring-[#4F46E5]"
              />
            </div>

            <div>
              <label for="email" class="block text-xs font-medium text-[#374151] mb-1">
                Email
              </label>
              <input
                id="email"
                type="text"
                [value]="user()?.email ?? ''"
                disabled
                class="w-full px-3 py-2 text-sm bg-[#F9FAFB] border border-[#E5E7EB] rounded-md text-[#6B7280]"
              />
            </div>
          </div>

          <div class="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label for="university" class="block text-xs font-medium text-[#374151] mb-1">
                University
              </label>
              <input
                id="university"
                type="text"
                formControlName="university"
                class="w-full px-3 py-2 text-sm bg-white border border-[#E5E7EB] rounded-md focus:outline-none focus:border-[#4F46E5] focus:ring-1 focus:ring-[#4F46E5]"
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
                class="w-full px-3 py-2 text-sm bg-white border border-[#E5E7EB] rounded-md focus:outline-none focus:border-[#4F46E5] focus:ring-1 focus:ring-[#4F46E5]"
              />
            </div>
          </div>

          <div class="grid grid-cols-1 sm:grid-cols-3 gap-4">
            <div>
              <label for="graduation_year" class="block text-xs font-medium text-[#374151] mb-1">
                Graduation year
              </label>
              <input
                id="graduation_year"
                type="number"
                formControlName="graduation_year"
                class="w-full px-3 py-2 text-sm bg-white border border-[#E5E7EB] rounded-md focus:outline-none focus:border-[#4F46E5] focus:ring-1 focus:ring-[#4F46E5]"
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
                class="w-full px-3 py-2 text-sm bg-white border border-[#E5E7EB] rounded-md focus:outline-none focus:border-[#4F46E5] focus:ring-1 focus:ring-[#4F46E5]"
              />
            </div>

            <div>
              <label for="experience_level" class="block text-xs font-medium text-[#374151] mb-1">
                Experience level
              </label>
              <select
                id="experience_level"
                formControlName="experience_level"
                class="w-full px-3 py-2 text-sm bg-white border border-[#E5E7EB] rounded-md focus:outline-none focus:border-[#4F46E5] focus:ring-1 focus:ring-[#4F46E5]"
              >
                <option value="fresher">Fresher</option>
                <option value="intern">Internship Experience</option>
                <option value="junior">Junior (0-2 yrs)</option>
              </select>
            </div>
          </div>

          <div>
            <label for="bio" class="block text-xs font-medium text-[#374151] mb-1">
              Academic & Career Focus
            </label>
            <textarea
              id="bio"
              rows="3"
              formControlName="bio"
              placeholder="Summarize your core strengths and target placement roles..."
              class="w-full px-3 py-2 text-sm bg-white border border-[#E5E7EB] rounded-md focus:outline-none focus:border-[#4F46E5] focus:ring-1 focus:ring-[#4F46E5]"
            ></textarea>
          </div>

          <div class="pt-2 flex justify-end">
            <button
              type="submit"
              [disabled]="saving() || form.invalid"
              class="px-4 py-2 rounded-md text-sm font-medium text-white bg-[#4F46E5] hover:bg-[#4338CA] disabled:opacity-50 transition-colors"
            >
              {{ saving() ? 'Saving...' : 'Save changes' }}
            </button>
          </div>
        </form>
      </div>
    </div>
  `,
})
export class ProfileComponent implements OnInit {
  private readonly fb = inject(FormBuilder);
  private readonly authService = inject(AuthService);

  protected readonly user = this.authService.user;
  protected readonly saving = signal(false);
  protected readonly successMessage = signal<string | null>(null);
  protected readonly errorMessage = signal<string | null>(null);

  protected readonly form = this.fb.group({
    full_name: ['', [Validators.required, Validators.minLength(2)]],
    university: [''],
    degree: [''],
    graduation_year: [null as number | null],
    target_role: [''],
    experience_level: ['fresher'],
    bio: [''],
  });

  ngOnInit(): void {
    const profile = this.authService.user()?.profile;
    if (profile) {
      this.form.patchValue({
        full_name: profile.full_name,
        university: profile.university ?? '',
        degree: profile.degree ?? '',
        graduation_year: profile.graduation_year,
        target_role: profile.target_role ?? '',
        experience_level: profile.experience_level,
        bio: profile.bio ?? '',
      });
    }
  }

  protected onSave(): void {
    if (this.form.invalid || this.saving()) return;

    this.saving.set(true);
    this.successMessage.set(null);
    this.errorMessage.set(null);

    const raw = this.form.getRawValue();
    this.authService
      .updateProfile({
        full_name: raw.full_name ?? '',
        university: raw.university?.trim() || null,
        degree: raw.degree?.trim() || null,
        graduation_year: raw.graduation_year ? Number(raw.graduation_year) : null,
        target_role: raw.target_role?.trim() || null,
        experience_level: raw.experience_level || 'fresher',
        bio: raw.bio?.trim() || null,
      })
      .subscribe({
        next: () => {
          this.saving.set(false);
          this.successMessage.set('Profile updated and persisted.');
        },
        error: (err: unknown) => {
          this.saving.set(false);
          if (err instanceof HttpErrorResponse) {
            const detail = (err.error as { detail?: string } | null)?.detail;
            this.errorMessage.set(detail ?? 'Failed to save profile changes.');
          } else {
            this.errorMessage.set('Unable to reach the profile service.');
          }
        },
      });
  }
}
