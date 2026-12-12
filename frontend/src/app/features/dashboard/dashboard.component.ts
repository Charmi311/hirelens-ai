import { CommonModule } from '@angular/common';
import { Component, OnInit, computed, inject, signal } from '@angular/core';
import { RouterLink } from '@angular/router';
import { CheckCircle2, Database, LucideAngularModule, Server, UserCheck } from 'lucide-angular';
import { HealthResponse } from '../../core/models/auth.models';
import { AuthService } from '../../core/services/auth.service';
import { HealthService } from '../../core/services/health.service';

@Component({
  selector: 'app-dashboard',
  standalone: true,
  imports: [CommonModule, RouterLink, LucideAngularModule],
  template: `
    <div class="space-y-6">
      <div class="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div>
          <h1 class="text-xl font-semibold text-[#111827] tracking-tight">
            Placement Dashboard
          </h1>
          <p class="mt-0.5 text-xs text-[#6B7280]">
            Foundation workspace connected to FastAPI authentication and PostgreSQL.
          </p>
        </div>
        <a
          routerLink="/profile"
          class="inline-flex items-center justify-center px-3 py-1.5 rounded-md border border-[#E5E7EB] bg-white hover:bg-[#F3F4F6] text-xs font-medium text-[#111827] transition-colors"
        >
          Edit student profile
        </a>
      </div>

      <!-- Summary Row -->
      <div class="grid grid-cols-1 md:grid-cols-3 gap-4">
        <div class="bg-white border border-[#E5E7EB] rounded-lg p-5">
          <div class="flex items-center justify-between text-xs text-[#6B7280] mb-2">
            <span>Student Account</span>
            <lucide-icon [img]="UserCheckIcon" [size]="15" class="text-[#4F46E5]"></lucide-icon>
          </div>
          <p class="text-base font-semibold text-[#111827] truncate">
            {{ user()?.profile?.full_name ?? user()?.email ?? 'Authenticated User' }}
          </p>
          <p class="mt-1 text-xs text-[#6B7280] truncate">
            {{ user()?.profile?.degree || 'Degree not set' }}
            @if (user()?.profile?.university) {
              <span> · {{ user()?.profile?.university }}</span>
            }
          </p>
        </div>

        <div class="bg-white border border-[#E5E7EB] rounded-lg p-5">
          <div class="flex items-center justify-between text-xs text-[#6B7280] mb-2">
            <span>Target Role</span>
            <lucide-icon [img]="CheckCircle2Icon" [size]="15" class="text-[#059669]"></lucide-icon>
          </div>
          <p class="text-base font-semibold text-[#111827]">
            {{ user()?.profile?.target_role || 'Not configured yet' }}
          </p>
          <p class="mt-1 text-xs text-[#6B7280] capitalize">
            Level: {{ user()?.profile?.experience_level || 'fresher' }}
            @if (user()?.profile?.graduation_year) {
              <span class="tabular-nums"> · Class of {{ user()?.profile?.graduation_year }}</span>
            }
          </p>
        </div>

        <div class="bg-white border border-[#E5E7EB] rounded-lg p-5">
          <div class="flex items-center justify-between text-xs text-[#6B7280] mb-2">
            <span>Backend & Database</span>
            <lucide-icon [img]="DatabaseIcon" [size]="15" class="text-[#4B5563]"></lucide-icon>
          </div>
          @if (healthLoading()) {
            <p class="text-sm text-[#6B7280]">Checking service health...</p>
          } @else if (healthError()) {
            <p class="text-sm font-medium text-[#DC2626]">{{ healthError() }}</p>
          } @else if (health(); as h) {
            <div class="flex items-center gap-2">
              <span
                class="inline-flex items-center px-2 py-0.5 rounded text-xs font-medium"
                [class.bg-[#ECFDF5]]="h.database === 'connected'"
                [class.text-[#059669]]="h.database === 'connected'"
                [class.bg-[#FEF2F2]]="h.database !== 'connected'"
                [class.text-[#DC2626]]="h.database !== 'connected'"
              >
                DB: {{ h.database }}
              </span>
              <span class="text-xs text-[#6B7280]">Mode: {{ h.external_mode }}</span>
            </div>
            <p class="mt-1.5 text-xs text-[#6B7280]">
              API status: <span class="font-medium text-[#111827]">{{ h.status }}</span>
            </p>
          }
        </div>
      </div>

      <!-- External Integrations Status (Live vs Demo) -->
      <div class="bg-white border border-[#E5E7EB] rounded-lg overflow-hidden">
        <div class="px-5 py-3.5 border-b border-[#E5E7EB] flex items-center justify-between">
          <div class="flex items-center gap-2">
            <lucide-icon [img]="ServerIcon" [size]="15" class="text-[#6B7280]"></lucide-icon>
            <h2 class="text-sm font-semibold text-[#111827]">External Integration Modes</h2>
          </div>
          <span class="text-xs text-[#6B7280]">Reported live by GET /api/v1/health</span>
        </div>
        <div class="divide-y divide-[#E5E7EB]">
          @for (item of integrationRows(); track item.name) {
            <div class="px-5 py-3 flex items-center justify-between text-xs">
              <span class="font-medium text-[#111827] capitalize">{{ item.name }}</span>
              <span
                class="px-2 py-0.5 rounded font-medium capitalize"
                [class.bg-[#ECFDF5]]="item.mode === 'live'"
                [class.text-[#059669]]="item.mode === 'live'"
                [class.bg-[#F3F4F6]]="item.mode !== 'live'"
                [class.text-[#4B5563]]="item.mode !== 'live'"
              >
                {{ item.mode }} mode
              </span>
            </div>
          } @empty {
            <div class="px-5 py-4 text-xs text-[#6B7280]">
              Integration status will appear once the backend API is reachable.
            </div>
          }
        </div>
      </div>

      <!-- Implementation Status Table -->
      <div class="bg-white border border-[#E5E7EB] rounded-lg overflow-hidden">
        <div class="px-5 py-3.5 border-b border-[#E5E7EB]">
          <h2 class="text-sm font-semibold text-[#111827]">Platform Modules</h2>
        </div>
        <div class="overflow-x-auto">
          <table class="w-full text-left text-xs">
            <thead class="bg-[#F9FAFB] text-[#6B7280] border-b border-[#E5E7EB]">
              <tr>
                <th class="px-5 py-2.5 font-medium">Module</th>
                <th class="px-5 py-2.5 font-medium">Phase</th>
                <th class="px-5 py-2.5 font-medium">Status</th>
                <th class="px-5 py-2.5 font-medium text-right">Route</th>
              </tr>
            </thead>
            <tbody class="divide-y divide-[#E5E7EB]">
              <tr>
                <td class="px-5 py-3 font-medium text-[#111827]">Authentication & Student Profile</td>
                <td class="px-5 py-3 text-[#6B7280]">Phase 2</td>
                <td class="px-5 py-3">
                  <span class="px-2 py-0.5 rounded bg-[#ECFDF5] text-[#059669] font-medium">Active</span>
                </td>
                <td class="px-5 py-3 text-right">
                  <a routerLink="/profile" class="text-[#4F46E5] hover:underline font-medium">Open</a>
                </td>
              </tr>
              @for (mod of upcomingModules; track mod.route) {
                <tr>
                  <td class="px-5 py-3 font-medium text-[#111827]">{{ mod.title }}</td>
                  <td class="px-5 py-3 text-[#6B7280]">{{ mod.phase }}</td>
                  <td class="px-5 py-3">
                    <span class="px-2 py-0.5 rounded bg-[#F3F4F6] text-[#4B5563] font-medium">Scheduled</span>
                  </td>
                  <td class="px-5 py-3 text-right">
                    <a [routerLink]="mod.route" class="text-[#6B7280] hover:text-[#111827]">Details</a>
                  </td>
                </tr>
              }
            </tbody>
          </table>
        </div>
      </div>
    </div>
  `,
})
export class DashboardComponent implements OnInit {
  private readonly authService = inject(AuthService);
  private readonly healthService = inject(HealthService);

  protected readonly user = this.authService.user;
  protected readonly health = signal<HealthResponse | null>(null);
  protected readonly healthLoading = signal(true);
  protected readonly healthError = signal<string | null>(null);

  protected readonly UserCheckIcon = UserCheck;
  protected readonly CheckCircle2Icon = CheckCircle2;
  protected readonly DatabaseIcon = Database;
  protected readonly ServerIcon = Server;

  protected readonly integrationRows = computed(() => {
    const h = this.health();
    if (!h) return [];
    return Object.entries(h.integrations).map(([name, mode]) => ({ name, mode }));
  });

  protected readonly upcomingModules = [
    { title: 'AI Resume Analyzer', phase: 'Phase 3', route: '/resume' },
    { title: 'Intelligent Job Matching', phase: 'Phase 4', route: '/jobs' },
    { title: 'AI Mock Interview (RAG)', phase: 'Phase 5', route: '/interview' },
    { title: 'Skill Gap & Roadmap', phase: 'Phase 6', route: '/skills' },
    { title: 'DSA Practice & Judge0', phase: 'Phase 6', route: '/dsa' },
  ];

  ngOnInit(): void {
    this.healthService.getHealth().subscribe({
      next: (res) => {
        this.health.set(res);
        this.healthLoading.set(false);
      },
      error: () => {
        this.healthError.set('Backend API unreachable');
        this.healthLoading.set(false);
      },
    });
  }
}
