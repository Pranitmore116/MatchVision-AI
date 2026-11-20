import { describe, it, expect } from 'vitest';
import { NAV_ITEMS } from '../components/layout/Sidebar';

describe('Navigation Structure', () => {
  it('defines all 11 required application routes', () => {
    expect(NAV_ITEMS).toHaveLength(11);
    
    const paths = NAV_ITEMS.map((item) => item.path);
    expect(paths).toContain('/');
    expect(paths).toContain('/analysis');
    expect(paths).toContain('/studio');
    expect(paths).toContain('/tactical');
    expect(paths).toContain('/players');
    expect(paths).toContain('/teams');
    expect(paths).toContain('/heatmaps');
    expect(paths).toContain('/evaluation');
    expect(paths).toContain('/experiments');
    expect(paths).toContain('/reports');
    expect(paths).toContain('/settings');
  });

  it('marks all 11 application routes as implemented in the final product', () => {
    expect(NAV_ITEMS).toHaveLength(11);
    for (const item of NAV_ITEMS) {
      expect(item.implemented).toBe(true);
    }
  });
});
