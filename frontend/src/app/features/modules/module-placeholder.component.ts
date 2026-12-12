import { CommonModule } from '@angular/common';
import { Component, inject } from '@angular/core';
import { ActivatedRoute, RouterLink } from '@angular/router';

@Component({
  selector: 'app-module-placeholder',
  standalone: true,
  imports: [CommonModule, RouterLink],
  template: `
    <div class="max-w-[680px] bg-white border border-[#E5E7EB] rounded-lg p-6 space-y-3">
      <span class="inline-flex px-2 py-0.5 rounded bg-[#EEF2FF] text-[#4F46E5] text-xs font-medium">
        {{ phase }}
      </span>
      <h1 class="text-lg font-semibold text-[#111827] tracking-tight">{{ title }}</h1>
      <p class="text-sm text-[#4B5563]">{{ description }}</p>
      <div class="pt-2">
        <a
          routerLink="/dashboard"
          class="inline-flex items-center px-3 py-1.5 rounded-md border border-[#E5E7EB] text-xs font-medium text-[#111827] hover:bg-[#F3F4F6]"
        >
          Back to Dashboard
        </a>
      </div>
    </div>
  `,
})
export class ModulePlaceholderComponent {
  private readonly route = inject(ActivatedRoute);

  protected readonly title = (this.route.snapshot.data['title'] as string | undefined) ?? 'Upcoming Module';
  protected readonly phase = (this.route.snapshot.data['phase'] as string | undefined) ?? 'Scheduled';
  protected readonly description =
    (this.route.snapshot.data['description'] as string | undefined) ??
    'This module will be implemented in the next project phase.';
}
