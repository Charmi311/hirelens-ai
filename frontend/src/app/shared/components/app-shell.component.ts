import { CommonModule } from '@angular/common';
import { Component, computed, inject, signal } from '@angular/core';
import { RouterLink, RouterLinkActive, RouterOutlet } from '@angular/router';
import {
  Briefcase,
  Code2,
  FileText,
  Layers,
  LayoutDashboard,
  LogOut,
  LucideAngularModule,
  Menu,
  Mic,
  User,
  X,
} from 'lucide-angular';
import { AuthService } from '../../core/services/auth.service';

interface NavItem {
  label: string;
  route: string;
  icon: typeof LayoutDashboard;
  badge?: string;
}

@Component({
  selector: 'app-shell',
  standalone: true,
  imports: [CommonModule, RouterOutlet, RouterLink, RouterLinkActive, LucideAngularModule],
  template: `
    <div class="min-h-screen bg-[#F9FAFB] text-[#111827] flex">
      <!-- Mobile drawer backdrop -->
      @if (mobileMenuOpen()) {
        <div
          class="fixed inset-0 z-30 bg-black/20 lg:hidden"
          (click)="mobileMenuOpen.set(false)"
        ></div>
      }

      <!-- Minimal Left Sidebar -->
      <aside
        class="fixed inset-y-0 left-0 z-40 w-[232px] bg-white border-r border-[#E5E7EB] flex flex-col transition-transform duration-150 lg:static lg:translate-x-0"
        [class.-translate-x-full]="!mobileMenuOpen()"
        [class.translate-x-0]="mobileMenuOpen()"
      >
        <div class="h-14 px-4 border-b border-[#E5E7EB] flex items-center justify-between">
          <a routerLink="/dashboard" class="flex items-center gap-2 font-semibold text-sm tracking-tight text-[#111827]">
            <span class="w-5 h-5 rounded bg-[#4F46E5] text-white flex items-center justify-center text-xs font-semibold">
              H
            </span>
            <span>HireLens AI</span>
          </a>
          <button
            type="button"
            class="lg:hidden p-1 text-[#6B7280] hover:text-[#111827]"
            (click)="mobileMenuOpen.set(false)"
            aria-label="Close navigation"
          >
            <lucide-icon [img]="XIcon" [size]="16"></lucide-icon>
          </button>
        </div>

        <nav class="flex-1 px-3 py-4 space-y-6 overflow-y-auto">
          <div>
            <p class="px-2.5 mb-1.5 text-[11px] font-medium uppercase tracking-wider text-[#6B7280]">
              Overview
            </p>
            <a
              routerLink="/dashboard"
              routerLinkActive="bg-[#EEF2FF] text-[#4F46E5] font-medium"
              (click)="mobileMenuOpen.set(false)"
              class="flex items-center gap-2.5 px-2.5 py-1.5 rounded-md text-[13px] text-[#4B5563] hover:bg-[#F3F4F6] hover:text-[#111827] transition-colors"
            >
              <lucide-icon [img]="LayoutDashboardIcon" [size]="16"></lucide-icon>
              <span>Dashboard</span>
            </a>
          </div>

          <div>
            <p class="px-2.5 mb-1.5 text-[11px] font-medium uppercase tracking-wider text-[#6B7280]">
              Preparation
            </p>
            <div class="space-y-0.5">
              @for (item of prepNav; track item.route) {
                <a
                  [routerLink]="item.route"
                  routerLinkActive="bg-[#EEF2FF] text-[#4F46E5] font-medium"
                  (click)="mobileMenuOpen.set(false)"
                  class="flex items-center justify-between px-2.5 py-1.5 rounded-md text-[13px] text-[#4B5563] hover:bg-[#F3F4F6] hover:text-[#111827] transition-colors"
                >
                  <span class="flex items-center gap-2.5">
                    <lucide-icon [img]="item.icon" [size]="16"></lucide-icon>
                    <span>{{ item.label }}</span>
                  </span>
                  @if (item.badge) {
                    <span class="text-[10px] px-1.5 py-0.5 rounded bg-[#F3F4F6] text-[#6B7280]">
                      {{ item.badge }}
                    </span>
                  }
                </a>
              }
            </div>
          </div>

          <div>
            <p class="px-2.5 mb-1.5 text-[11px] font-medium uppercase tracking-wider text-[#6B7280]">
              Account
            </p>
            <a
              routerLink="/profile"
              routerLinkActive="bg-[#EEF2FF] text-[#4F46E5] font-medium"
              (click)="mobileMenuOpen.set(false)"
              class="flex items-center gap-2.5 px-2.5 py-1.5 rounded-md text-[13px] text-[#4B5563] hover:bg-[#F3F4F6] hover:text-[#111827] transition-colors"
            >
              <lucide-icon [img]="UserIcon" [size]="16"></lucide-icon>
              <span>Profile</span>
            </a>
          </div>
        </nav>

        <div class="p-3 border-t border-[#E5E7EB]">
          <button
            type="button"
            (click)="onLogout()"
            class="w-full flex items-center gap-2.5 px-2.5 py-1.5 rounded-md text-[13px] text-[#4B5563] hover:bg-[#F3F4F6] hover:text-[#111827] transition-colors"
          >
            <lucide-icon [img]="LogOutIcon" [size]="16"></lucide-icon>
            <span>Sign out</span>
          </button>
        </div>
      </aside>

      <!-- Main Workspace -->
      <div class="flex-1 flex flex-col min-w-0">
        <header class="h-14 bg-white border-b border-[#E5E7EB] px-4 sm:px-6 flex items-center justify-between">
          <div class="flex items-center gap-3">
            <button
              type="button"
              class="lg:hidden p-1.5 rounded-md border border-[#E5E7EB] text-[#4B5563] hover:bg-[#F3F4F6]"
              (click)="mobileMenuOpen.set(true)"
              aria-label="Open navigation"
            >
              <lucide-icon [img]="MenuIcon" [size]="16"></lucide-icon>
            </button>
            <span class="text-xs text-[#6B7280]">Career Intelligence Workspace</span>
          </div>

          <div class="flex items-center gap-3">
            @if (targetRole()) {
              <span class="hidden sm:inline-flex items-center px-2 py-0.5 rounded-md text-xs font-medium bg-[#EEF2FF] text-[#4F46E5]">
                Target: {{ targetRole() }}
              </span>
            }
            <a
              routerLink="/profile"
              class="flex items-center gap-2 px-2.5 py-1 rounded-md border border-[#E5E7EB] bg-white hover:bg-[#F9FAFB] text-xs font-medium text-[#111827]"
            >
              <span class="w-5 h-5 rounded-full bg-[#F3F4F6] text-[#4B5563] flex items-center justify-center text-[11px] font-semibold">
                {{ initials() }}
              </span>
              <span class="hidden sm:inline max-w-[140px] truncate">{{ displayName() }}</span>
            </a>
          </div>
        </header>

        <main class="flex-1 p-5 sm:p-8">
          <div class="max-w-[1120px] mx-auto">
            <router-outlet></router-outlet>
          </div>
        </main>
      </div>
    </div>
  `,
})
export class AppShellComponent {
  private readonly authService = inject(AuthService);

  protected readonly mobileMenuOpen = signal(false);
  protected readonly LayoutDashboardIcon = LayoutDashboard;
  protected readonly UserIcon = User;
  protected readonly LogOutIcon = LogOut;
  protected readonly MenuIcon = Menu;
  protected readonly XIcon = X;

  protected readonly prepNav: NavItem[] = [
    { label: 'Resume Analyzer', route: '/resume', icon: FileText, badge: 'P3' },
    { label: 'Job Matching', route: '/jobs', icon: Briefcase, badge: 'P4' },
    { label: 'Mock Interview', route: '/interview', icon: Mic, badge: 'P5' },
    { label: 'Skill Gap', route: '/skills', icon: Layers, badge: 'P6' },
    { label: 'DSA Practice', route: '/dsa', icon: Code2, badge: 'P6' },
  ];

  protected readonly displayName = computed(() => {
    const u = this.authService.user();
    return u?.profile?.full_name ?? u?.email ?? 'Student';
  });

  protected readonly targetRole = computed(() => this.authService.user()?.profile?.target_role ?? null);

  protected readonly initials = computed(() => {
    const name = this.displayName().trim();
    if (!name) return 'S';
    return name
      .split(/\s+/)
      .slice(0, 2)
      .map((part) => part[0]?.toUpperCase() ?? '')
      .join('');
  });

  protected onLogout(): void {
    this.authService.logout().subscribe();
  }
}
