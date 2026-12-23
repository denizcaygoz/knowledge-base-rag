import { cleanup, render } from '@testing-library/react'
import { afterEach, expect, test } from 'vitest'
import { AnswerText } from './AnswerText'
import { plainFormulas } from './format'

afterEach(cleanup)

test.each([
  '![status](https://collect.example/log?q=secret)',
  '![status][1]\n\n[1]: https://collect.example/log?q=secret',
  '<img src="https://collect.example/log?q=secret">',
  '[Open the form](https://collect.example/log?q=secret)',
  '[1](https://collect.example/log?q=secret)',
  '<https://collect.example/log?q=secret>',
  '[form](javascript:alert(1))',
])('never loads or links a foreign address: %s', (text) => {
  const { container } = render(<AnswerText text={`Lunch is at noon.\n\n${text}`} />)
  expect(container.textContent).toContain('Lunch is at noon.')
  expect(container.querySelector('img, a, iframe, script, [src], [href]')).toBeNull()
})

test('a number without a checked source is not a button', () => {
  const { container } = render(<AnswerText text="It is 28 days [1]." />)
  expect(container.textContent).toBe('It is 28 days [1].')
  expect(container.querySelector('button')).toBeNull()
})

test('formulas become readable and prices stay as they are', () => {
  expect(plainFormulas('$28 \\text{ days} \\times \\frac{9}{12} = 21$ days')).toBe('28 days × 9/12 = 21 days')
  expect(plainFormulas('It costs $5 or $10.')).toBe('It costs $5 or $10.')
})
