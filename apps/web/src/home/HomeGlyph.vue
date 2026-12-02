<script setup lang="ts">
defineProps<{ name: string }>()

const paths: Record<string, string> = {
  'project-context': 'M12 2.75 21 7.8v8.4l-9 5.05-9-5.05V7.8l9-5.05ZM3 7.8l9 5.05 9-5.05M12 12.85v8.4',
  'problem-evidence': 'M14.5 2.75H5.75v18.5h12.5V6.5l-3.75-3.75Zm0 0V7h3.75M8.5 10.5h6.75M8.5 14h6.75M8.5 17.5h4.25',
  specification: 'M20.2 9a8.75 8.75 0 1 1-5.2-5.2M16.3 11.1a4.4 4.4 0 1 1-3.4-3.4M12 12l8-8m-3.3.5L20 4l.5-3.2m-.5 3.2 3.25-.5',
  'engineering-intent': 'm12 3 9.5 5-9.5 5-9.5-5L12 3ZM2.5 12l9.5 5 9.5-5m-19 4 9.5 5 9.5-5',
  'software-change': 'm7.5 7.5-5 4.5 5 4.5m9-9 5 4.5-5 4.5M14.5 4l-5 16',
  verification: 'M12 2.5c2.8 2 5.4 2.6 8 2.8v6.2c0 4.7-3.5 7.9-8 10-4.5-2.1-8-5.3-8-10V5.3c2.6-.2 5.2-.8 8-2.8Zm-3.4 9.3 2.55 2.55 4.9-5',
  'runtime-outcome': 'M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0Zm-11.2-4.3 6.3 4.3-6.3 4.3V7.7Z',
  'next-change': 'M20.5 4v5.25h-5.25M3.5 20v-5.25h5.25M3.4 9.25A8.9 8.9 0 0 1 18.7 6.5l1.8 2.75m-17 5.5 1.8 2.75a8.9 8.9 0 0 0 15.3-2.75',
}
</script>

<template>
  <svg aria-hidden="true" viewBox="0 0 24 24" width="24" height="24" fill="none">
    <path :d="paths[name]" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" />
  </svg>
</template>