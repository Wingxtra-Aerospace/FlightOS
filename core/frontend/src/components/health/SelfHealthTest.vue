<template>
  <v-container>
    <v-row
      class="mb-6 mt-6"
      justify="center"
      no-gutters
    >
      <v-alert
        v-if="is_running_factory"
        border="top"
        colored-border
        type="warning"
        elevation="2"
        dismissible
        @click="onFactoryWarningClick"
      >
        <!-- eslint-disable-next-line vue/no-v-html, max-len -->
        <span v-html="t`This vehicle is running its &quot;factory&quot; version of FlightOS. This generally means something went wrong, and the system reverted to this version in order to recover. Please file an issue at <a href='https://github.com/Wingxtra-Aerospace/FlightOS/issues' target='_blank'>FlightOS/issues</a> or contact <a href='https://wingxtra.com' target='_blank'>Wingxtra Aerospace</a>. Please include the <a href='#' class='js-download-logs'>System logs</a> if possible, and what you were doing when this happened.`" />
      </v-alert>
    </v-row>
  </v-container>
</template>

<script lang="ts">
import Vue from 'vue'

import commander from '@/store/commander'
import * as VCU from '@/utils/version_chooser'

export default Vue.extend({
  name: 'SelfHealthTest',
  data: () => ({
    is_running_factory: false,
  }),
  async mounted() {
    await VCU.loadCurrentVersion()
      .then((image) => {
        if (image.tag === 'factory') {
          this.is_running_factory = true
        }
      })
  },
  methods: {
    downloadLogs(): void {
      window.open(`${commander.API_URL}/services/download_system_logs`, '_blank')
    },
    onFactoryWarningClick(event: MouseEvent): void {
      const target = event.target as HTMLElement | null
      if (target?.closest('.js-download-logs')) {
        event.preventDefault()
        this.downloadLogs()
      }
    },
  },
})
</script>
