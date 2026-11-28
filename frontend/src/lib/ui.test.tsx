import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { Bar, ErrorBox, pct } from '../components/ui'
import { errMsg } from './api'

describe('ui helpers', () => {
  it('formats percentages and nulls', () => { expect(pct(0.456)).toBe('46%'); expect(pct(null)).toBe('-') })
  it('renders errors with alert role and nothing when empty', () => {
    const { rerender } = render(<ErrorBox>Boom</ErrorBox>)
    expect(screen.getByRole('alert').textContent).toBe('Boom')
    rerender(<ErrorBox>{''}</ErrorBox>)
    expect(screen.queryByRole('alert')).toBeNull()
  })
  it('progress bar exposes value', () => { render(<Bar value={0.5} />); expect(screen.getByRole('progressbar').getAttribute('aria-valuenow')).toBe('50') })
  it('extracts API error messages', () => {
    expect(errMsg({ response: { data: { detail: 'Nope' } } })).toBe('Nope')
    expect(errMsg({ response: { data: { email: ['bad'] } } })).toBe('email: bad')
  })
})
