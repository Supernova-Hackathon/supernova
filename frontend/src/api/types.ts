// Contract types. Match backend/app/contracts/models.py (work orders section 5).

export type KeyState = 'key set' | 'key not set'

export type CapabilityStatus = {
  /** The active provider: openai, browser or rules. */
  active: string
  chain: string[]
  openai: KeyState
}

export type StatusResponse = {
  stt: CapabilityStatus
  llm: CapabilityStatus
  tts: CapabilityStatus
  openai_key: KeyState
  storage: 'dynamodb-local'
}
