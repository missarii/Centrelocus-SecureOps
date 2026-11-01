import { describe, expect, it } from 'vitest'
import { mount } from '@vue/test-utils'
import StatusBadge from '@/components/common/StatusBadge.vue'
import SeverityBadge from '@/components/common/SeverityBadge.vue'

describe('status and severity badges', () => {
  it('renders a readable label for a status code', () => {
    const wrapper = mount(StatusBadge, { props: { status: 'in_progress' } })
    expect(wrapper.text()).toContain('In Progress')
  })

  it('falls back to the raw status for unknown values', () => {
    const wrapper = mount(StatusBadge, { props: { status: 'custom_state' } })
    expect(wrapper.text()).toContain('Custom State')
  })

  it('marks critical severity with the critical tone', () => {
    const wrapper = mount(SeverityBadge, { props: { severity: 'critical' } })
    expect(wrapper.text().toLowerCase()).toContain('critical')
    expect(wrapper.html()).toContain('text-red-700')
  })
})
