/**
 * src/utils/cropImages.ts
 *
 * Real crop photography resolver mapping agricultural crop types
 * to curated high-resolution local field photography.
 */

export function getCropImage(cropType?: string): string {
  if (!cropType) return '/crops/farm_hero.jpg';
  const c = cropType.toLowerCase().trim();

  if (c.includes('wheat') || c.includes('grain')) return '/crops/wheat.jpg';
  if (c.includes('rose') || c.includes('flower') || c.includes('floriculture')) return '/crops/rose.jpg';
  if (c.includes('cotton')) return '/crops/cotton.jpg';
  if (c.includes('tomato') || c.includes('solanaceous')) return '/crops/tomato.jpg';
  if (c.includes('rice') || c.includes('paddy')) return '/crops/rice.jpg';
  if (c.includes('corn') || c.includes('maize')) return '/crops/corn.jpg';

  return '/crops/farm_hero.jpg';
}

export function getFarmHeroImage(): string {
  return '/crops/farm_hero.jpg';
}
