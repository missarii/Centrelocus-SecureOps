<script setup lang="ts">
const props = withDefaults(defineProps<{ name: string; size?: number }>(), { size: 18 })

const paths: Record<string, string> = {
  grid: 'M3 3h7v7H3zM14 3h7v7h-7zM14 14h7v7h-7zM3 14h7v7H3z',
  shield: 'M12 3l7 3v6c0 4.5-3 7.5-7 9-4-1.5-7-4.5-7-9V6l7-3z',
  server: 'M4 5h16v5H4zM4 14h16v5H4zM7 7.5h.01M7 16.5h.01',
  bug: 'M9 4l1.5 2h3L15 4M7 10h10v5a5 5 0 01-10 0v-5zM4 12h3M17 12h3M5 17l2-1M19 17l-2-1M5 7l2 1M19 7l-2 1',
  'alert-triangle': 'M12 4l9 16H3L12 4zM12 10v4M12 17h.01',
  wrench: 'M14.7 6.3a4 4 0 105.6 5.6L9.2 23 1 14.8 14.7 6.3zM6 18h.01',
  radar: 'M12 12l7-5M12 3a9 9 0 109 9M12 8a4 4 0 104 4',
  calendar: 'M4 5h16v16H4zM8 3v4M16 3v4M4 10h16',
  plug: 'M9 3v6M15 3v6M6 9h12v3a6 6 0 01-12 0zM12 18v3',
  'check-square': 'M4 4h16v16H4zM8 12l3 3 5-6',
  'file-text': 'M6 2h8l4 4v16H6zM14 2v5h5M9 12h6M9 16h6M9 8h2',
  users: 'M8 11a4 4 0 100-8 4 4 0 000 8zM2 22v-2a5 5 0 015-5h2a5 5 0 015 5v2M17 11a4 4 0 000-8M22 22v-2a5 5 0 00-3-4.6',
  key: 'M15 7a4 4 0 110 8 4 4 0 010-8zM11 11L2 20v2h3l2-2 2 1 2-2-1-2 2-2',
  bell: 'M6 9a6 6 0 1112 0c0 5 2 6 2 6H4s2-1 2-6zM10 20a2 2 0 004 0',
  settings: 'M12 15a3 3 0 100-6 3 3 0 000 6zM19.4 15a1.7 1.7 0 00.3 1.9l.1.1a2 2 0 11-2.8 2.8l-.1-.1a1.7 1.7 0 00-1.9-.3 1.7 1.7 0 00-1 1.5V21a2 2 0 11-4 0v-.1a1.7 1.7 0 00-1.1-1.5 1.7 1.7 0 00-1.9.3l-.1.1a2 2 0 11-2.8-2.8l.1-.1a1.7 1.7 0 00.3-1.9 1.7 1.7 0 00-1.5-1H3a2 2 0 110-4h.1a1.7 1.7 0 001.5-1.1 1.7 1.7 0 00-.3-1.9l-.1-.1a2 2 0 112.8-2.8l.1.1a1.7 1.7 0 001.9.3H9a1.7 1.7 0 001-1.5V3a2 2 0 114 0v.1a1.7 1.7 0 001 1.5 1.7 1.7 0 001.9-.3l.1-.1a2 2 0 112.8 2.8l-.1.1a1.7 1.7 0 00-.3 1.9V9a1.7 1.7 0 001.5 1H21a2 2 0 110 4h-.1a1.7 1.7 0 00-1.5 1z',
  'log-out': 'M9 21H5a2 2 0 01-2-2V5a2 2 0 012-2h4M16 17l5-5-5-5M21 12H9',
  search: 'M11 19a8 8 0 100-16 8 8 0 000 16zM21 21l-4.3-4.3',
  plus: 'M12 5v14M5 12h14',
  refresh: 'M21 12a9 9 0 11-3-6.7M21 4v5h-5',
  download: 'M21 15v4a2 2 0 01-2 2H5a2 2 0 01-2-2v-4M7 10l5 5 5-5M12 15V3',
  upload: 'M21 15v4a2 2 0 01-2 2H5a2 2 0 01-2-2v-4M17 8l-5-5-5 5M12 3v12',
  close: 'M18 6L6 18M6 6l12 12',
  menu: 'M3 6h18M3 12h18M3 18h18',
  'external-link': 'M18 13v6a2 2 0 01-2 2H5a2 2 0 01-2-2V8a2 2 0 012-2h6M15 3h6v6M10 14L21 3',
  clock: 'M12 21a9 9 0 100-18 9 9 0 000 18zM12 7v5l3 2',
  check: 'M20 6L9 17l-5-5',
  x: 'M18 6L6 18M6 6l12 12',
  'arrow-left': 'M19 12H5M12 19l-7-7 7-7',
  'arrow-right': 'M5 12h14M12 5l7 7-7 7',
  'chevron-down': 'M6 9l6 6 6-6',
  'chevron-left': 'M15 18l-6-6 6-6',
  'chevron-right': 'M9 18l6-6-6-6',
  activity: 'M3 12h4l3 8 4-16 3 8h4',
  lock: 'M5 11h14v10H5zM8 11V7a4 4 0 018 0v4',
  eye: 'M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7S2 12 2 12zM12 15a3 3 0 100-6 3 3 0 000 6z',
  filter: 'M3 5h18l-7 8v6l-4 2v-8L3 5z',
  database: 'M12 8c5 0 8-1.3 8-3s-3-3-8-3-8 1.3-8 3 3 3 8 3zM4 5v14c0 1.7 3 3 8 3s8-1.3 8-3V5M4 12c0 1.7 3 3 8 3s8-1.3 8-3',
  layers: 'M12 2l9 5-9 5-9-5 9-5zM3 12l9 5 9-5M3 17l9 5 9-5',
  play: 'M6 4l14 8-14 8V4z',
  ban: 'M12 21a9 9 0 100-18 9 9 0 000 18zM5.6 5.6l12.8 12.8',
  user: 'M12 12a4 4 0 100-8 4 4 0 000 8zM4 22v-2a6 6 0 016-6h4a6 6 0 016 6v2',
  edit: 'M12 20h9M16.5 3.5a2.1 2.1 0 013 3L7 19l-4 1 1-4L16.5 3.5z',
  trash: 'M3 6h18M8 6V4h8v2M19 6l-1 15H6L5 6M10 11v6M14 11v6',
  info: 'M12 21a9 9 0 100-18 9 9 0 000 18zM12 11v5M12 8h.01',
  'alert-circle': 'M12 21a9 9 0 100-18 9 9 0 000 18zM12 8v5M12 16h.01',
  'bar-chart': 'M4 20V10M10 20V4M16 20v-7M22 20H2',
  'pie-chart': 'M21.2 15.9A9 9 0 118.1 2.8M12 2v10h10a10 10 0 00-10-10z',
  list: 'M8 6h13M8 12h13M8 18h13M3 6h.01M3 12h.01M3 18h.01',
  slash: 'M12 21a9 9 0 100-18 9 9 0 000 18zM5.6 5.6l12.8 12.8',
  'shield-check': 'M12 3l7 3v6c0 4.5-3 7.5-7 9-4-1.5-7-4.5-7-9V6l7-3zM9 12l2 2 4-4',
}
</script>

<template>
  <svg
    :width="props.size"
    :height="props.size"
    viewBox="0 0 24 24"
    fill="none"
    stroke="currentColor"
    stroke-width="1.8"
    stroke-linecap="round"
    stroke-linejoin="round"
    aria-hidden="true"
    class="shrink-0"
  >
    <path :d="paths[props.name] || paths.info" />
  </svg>
</template>
