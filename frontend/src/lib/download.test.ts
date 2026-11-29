import { exportFileName, jsonBlob } from './download'

describe('exportFileName', () => {
  it('uses the local date as YYYYMMDD with zero padding', () => {
    expect(exportFileName(new Date(2026, 0, 5, 23, 59))).toBe('sanket-export-20260105.json')
    expect(exportFileName(new Date(2026, 10, 29))).toBe('sanket-export-20261129.json')
  })
})

describe('jsonBlob', () => {
  it('holds the data as indented JSON with the JSON type', async () => {
    const blob = jsonBlob({ a: 1 })

    expect(blob.type).toBe('application/json')
    expect(JSON.parse(await blob.text())).toEqual({ a: 1 })
  })
})
