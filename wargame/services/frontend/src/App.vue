<script setup>
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'

const config = ref(null)
const catalog = ref(null)
const connectionState = ref('loading')
const game = ref('tictactoe')
const mode = ref('local_pvp')
const difficulty = ref('medium')
const matchId = ref(null)
const toMove = ref('player_1')
const playerSide = ref(null)
const movePending = ref(false)
const outcome = ref('')
const events = ref([])
const board = ref([])
const selectedSquare = ref(null)
const activePanel = ref('events')
const history = ref([])
const stats = ref([])
const leaderboard = ref([])
const authOpen = ref(false)
const authMode = ref('login')
const authForm = ref({ username: '', email: '', password: '' })
const authError = ref('')
const session = ref(JSON.parse(localStorage.getItem('wargame.session') || 'null'))
let socket
let reconnectTimer
let reconnectAttempts = 0
let manualClose = false

const gameMeta = {
  tictactoe: { name: 'Tic-Tac-Toe', mark: 'TT', size: 3, note: 'Three marks. One clean line.' },
  chess: { name: 'Chess', mark: 'CH', size: 8, note: 'Command sixty-four contested squares.' },
  gomoku: { name: 'GoMoku', mark: 'GO', size: 15, note: 'Five stones decide the field.' },
}
const modes = computed(() => [
  ['local_pvp', 'Local duel'],
  ['local_vs_agent', 'Versus agent'],
  ['online_pvp', 'Online casual'],
  ['online_pvp_ranked', 'Online ranked'],
].filter(([key]) => catalog.value?.features?.[key]))
const games = computed(() => catalog.value?.games_enabled || [])
const difficulties = computed(() => catalog.value?.agent_difficulties_enabled || [])
const boardSize = computed(() => gameMeta[game.value]?.size || 3)
const canPlay = computed(() => {
  if (connectionState.value !== 'online' || !matchId.value || outcome.value || movePending.value) return false
  return mode.value === 'local_pvp' || (!!playerSide.value && toMove.value === playerSide.value)
})
const turnLabel = computed(() => {
  if (outcome.value) return outcome.value
  if (movePending.value) return 'submitting move'
  if (mode.value !== 'local_pvp' && playerSide.value && toMove.value !== playerSide.value) {
    return mode.value === 'local_vs_agent' ? 'agent thinking' : 'opponent turn'
  }
  return toMove.value.replace('_', ' ')
})
const latestEvent = computed(() => events.value[0]?.label || 'Awaiting command')

function blankBoard() {
  if (game.value === 'chess') {
    return [
      ['♜','♞','♝','♛','♚','♝','♞','♜'],
      ['♟','♟','♟','♟','♟','♟','♟','♟'],
      ...Array.from({ length: 4 }, () => Array(8).fill('')),
      ['♙','♙','♙','♙','♙','♙','♙','♙'],
      ['♖','♘','♗','♕','♔','♗','♘','♖'],
    ]
  }
  return Array.from({ length: boardSize.value }, () => Array(boardSize.value).fill(''))
}

function resetBoard() {
  board.value = blankBoard()
  matchId.value = null
  outcome.value = ''
  selectedSquare.value = null
  toMove.value = 'player_1'
  playerSide.value = null
  movePending.value = false
}

watch(game, resetBoard)
watch(mode, () => {
  if (mode.value !== 'local_vs_agent') difficulty.value = difficulties.value[0] || 'easy'
})

async function loadConfig() {
  try {
    const response = await fetch('/config/config.json', { cache: 'no-store' })
    if (!response.ok) throw new Error(`HTTP ${response.status}`)
    config.value = await response.json()
    document.title = config.value.app_title
    if (config.value.feature_flags_source === 'static') {
      const { games_enabled, agent_difficulties_enabled = [], ...features } = config.value.static_features
      catalog.value = { features, games_enabled, agent_difficulties_enabled }
    }
    connect()
  } catch (error) {
    connectionState.value = 'config error'
    addEvent('Configuration failed', error.message, 'error')
  }
}

function connect() {
  clearTimeout(reconnectTimer)
  connectionState.value = 'connecting'
  socket = new WebSocket(config.value.websocket_url)
  socket.addEventListener('open', () => {
    connectionState.value = 'online'
    reconnectAttempts = 0
    addEvent('Gateway connected', 'Feature catalog synchronized', 'system')
    if (session.value?.access_token) send('auth.token.validate', { access_token: session.value.access_token })
  })
  socket.addEventListener('message', ({ data }) => {
    try { handleFrame(JSON.parse(data)) }
    catch { addEvent('Malformed server frame', data, 'error') }
  })
  socket.addEventListener('close', () => {
    connectionState.value = 'offline'
    if (!manualClose) scheduleReconnect()
  })
  socket.addEventListener('error', () => addEvent('Connection interrupted', 'Retrying gateway', 'error'))
}

function scheduleReconnect() {
  const policy = config.value?.reconnect || {}
  if (policy.enabled === false) return
  reconnectAttempts += 1
  if (policy.max_attempts && reconnectAttempts > policy.max_attempts) return
  const delay = Math.min(
    (policy.initial_backoff_ms || 500) * (2 ** (reconnectAttempts - 1)),
    policy.max_backoff_ms || 15000,
  )
  reconnectTimer = setTimeout(connect, delay)
}

function send(type, data) {
  if (socket?.readyState !== WebSocket.OPEN) {
    addEvent('Command not sent', 'Gateway is offline', 'error')
    return null
  }
  const request_id = crypto.randomUUID()
  socket.send(JSON.stringify({ type, request_id, data }))
  return request_id
}

function handleFrame(frame) {
  if (frame.type === 'server.features') {
    catalog.value = frame.data
    game.value = frame.data.games_enabled[0]
    difficulty.value = frame.data.agent_difficulties_enabled[0] || 'easy'
    mode.value = frame.data.features.local_pvp ? 'local_pvp' : modes.value[0]?.[0]
    resetBoard()
    return
  }
  const data = frame.data || {}
  const title = frame.type.split('.').map(capitalize).join(' / ')
  addEvent(title, data.message || data.reason || summarize(data), frame.type.includes('failed') || frame.type.includes('rejected') || frame.type === 'server.error' ? 'error' : 'event')

  if (frame.type === 'auth.login.succeeded' || frame.type === 'auth.token.validated') {
    session.value = { ...session.value, ...data }
    localStorage.setItem('wargame.session', JSON.stringify(session.value))
    authOpen.value = false
    authError.value = ''
  } else if (frame.type === 'auth.register.succeeded') {
    authMode.value = 'login'
    authError.value = 'Account created. Sign in to continue.'
  } else if (frame.type.startsWith('auth.') && (frame.type.endsWith('.failed') || frame.type.endsWith('.rejected'))) {
    authError.value = data.message || String(data.reason || 'Authentication failed').replaceAll('_', ' ')
    if (frame.type === 'auth.token.rejected') signOut()
  } else if (frame.type.includes('.match.created') || frame.type.includes('.matched')) {
    matchId.value = data.match_id
    outcome.value = ''
    const participants = Array.isArray(data.participants) ? data.participants : []
    const owned = session.value?.user_id
      ? participants.find(participant => participant.user_id === session.value.user_id)
      : participants.find(participant => participant.kind === 'human')
    playerSide.value = owned?.side || null
  } else if (frame.type.includes('.match.started')) {
    matchId.value = data.match_id
    toMove.value = data.to_move
  } else if (frame.type.includes('.move.accepted')) {
    movePending.value = false
    applyMove(data.move, data.by_side)
    toMove.value = data.next_to_move
    applyBoardState(data.board_state)
  } else if (frame.type.includes('.state.updated')) {
    matchId.value = data.match_id
    toMove.value = data.to_move
    applyBoardState(data.board_state)
  } else if (frame.type.includes('.match.finished')) {
    movePending.value = false
    outcome.value = String(data.result?.outcome || 'finished').replaceAll('_', ' ')
    toMove.value = 'none'
  } else if (frame.type === 'history.user.list.produced') {
    history.value = data.items || []
  } else if (frame.type === 'stats.user.produced') {
    stats.value = data.stats || []
  } else if (frame.type.includes('leaderboard') && frame.type.endsWith('.produced')) {
    leaderboard.value = data.entries || []
  } else if (frame.type.includes('.move.rejected') || frame.type === 'server.error' || frame.type === 'server.timeout') movePending.value = false
}

function applyBoardState(state) {
  const cells = state?.board || state?.cells
  if (Array.isArray(cells) && Array.isArray(cells[0])) board.value = cells
}

function applyMove(move, side) {
  if (!move) return
  const next = board.value.map(row => [...row])
  if (move.uci) {
    const fromCol = move.uci.charCodeAt(0) - 97
    const fromRow = 8 - Number(move.uci[1])
    const toCol = move.uci.charCodeAt(2) - 97
    const toRow = 8 - Number(move.uci[3])
    next[toRow][toCol] = next[fromRow][fromCol]
    next[fromRow][fromCol] = ''
  } else if (Number.isInteger(move.row) && Number.isInteger(move.col)) {
    next[move.row][move.col] = game.value === 'tictactoe'
      ? (side === 'player_2' ? 'O' : 'X')
      : (side === 'player_2' ? '○' : '●')
  }
  board.value = next
}

function startMatch() {
  resetBoard()
  if ((mode.value === 'online_pvp' || mode.value === 'online_pvp_ranked') && !session.value) {
    authOpen.value = true
    return
  }
  if (mode.value.startsWith('online_')) {
    send('matchmaking.join', {
      game_type: game.value,
      ranked: mode.value === 'online_pvp_ranked',
      display_name: session.value.username,
    })
    return
  }
  const requesters = [{ kind: 'human', ...(session.value?.user_id ? { user_id: session.value.user_id } : {}) }]
  if (mode.value === 'local_pvp') requesters.push({ kind: 'human' })
  else requesters.push({ kind: 'agent' })
  send('game.match.create', {
    game_type: game.value,
    mode: mode.value,
    ...(mode.value === 'local_vs_agent' ? { difficulty: difficulty.value } : {}),
    ...(game.value === 'gomoku' ? { board_size: 15 } : {}),
    requesters,
  })
}

function cellClick(row, col) {
  if (!canPlay.value) return
  if (game.value === 'chess') {
    if (!selectedSquare.value) {
      if (board.value[row][col]) selectedSquare.value = { row, col }
      return
    }
    const from = selectedSquare.value
    selectedSquare.value = null
    const uci = `${String.fromCharCode(97 + from.col)}${8 - from.row}${String.fromCharCode(97 + col)}${8 - row}`
    submitMove({ uci })
  } else if (!board.value[row][col]) {
    submitMove({ row, col })
  }
}

function submitMove(move) {
  const requestId = send('game.move.submit', {
    match_id: matchId.value,
    game_type: game.value,
    move,
    submitted_by: {
      kind: 'human',
      side: toMove.value,
      ...(session.value?.user_id ? { user_id: session.value.user_id } : {}),
    },
  })
  if (requestId) movePending.value = true
}

function submitAuth() {
  authError.value = ''
  const data = { username: authForm.value.username, password: authForm.value.password }
  if (authMode.value === 'register' && authForm.value.email) data.email = authForm.value.email
  send(`auth.${authMode.value}`, data)
}

function signOut() {
  session.value = null
  localStorage.removeItem('wargame.session')
}

function openPanel(panel) {
  activePanel.value = panel
  if (!session.value && panel !== 'leaderboard') {
    authOpen.value = true
    return
  }
  if (panel === 'history') send('history.list', { user_id: session.value.user_id, game_type: game.value, page: 1, page_size: 20 })
  if (panel === 'stats') send('stats.user', { user_id: session.value.user_id, game_type: game.value })
  if (panel === 'leaderboard') send('leaderboard', { game_type: game.value, top_n: 20 })
}

function addEvent(label, detail, kind = 'event') {
  events.value.unshift({ id: crypto.randomUUID(), label, detail, kind, time: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }) })
  events.value = events.value.slice(0, 40)
}
function capitalize(value) { return value ? value[0].toUpperCase() + value.slice(1) : '' }
function summarize(data) {
  if (data.match_id) return `Match ${data.match_id.slice(0, 8)}`
  if (data.position) return `Queue position ${data.position}`
  return 'Event received'
}
function displayGame(value) { return gameMeta[value]?.name || value }

onMounted(loadConfig)
onBeforeUnmount(() => {
  manualClose = true
  clearTimeout(reconnectTimer)
  socket?.close()
})
</script>

<template>
  <div class="app-shell">
    <header class="topbar">
      <a class="brand" href="#" aria-label="Adaptive Wargame home">
        <span class="brand-sigil">AW</span>
        <span><strong>{{ config?.app_title || 'Adaptive Wargame' }}</strong></span>
      </a>
      <div class="status"><i :class="connectionState"></i>{{ connectionState }}</div>
      <div class="identity" v-if="catalog?.features?.user_login">
        <button v-if="!session" class="text-button" @click="authOpen = true">Operator sign in</button>
        <template v-else><span>{{ session.username }}</span><button class="text-button" @click="signOut">Sign out</button></template>
      </div>
    </header>

    <main>
      <section v-if="catalog" class="workspace">
        <aside class="setup-panel">
          <div class="section-number">01</div><h2>Select discipline</h2>
          <div class="game-list">
            <button v-for="key in games" :key="key" :class="['game-option', { active: game === key }]" @click="game = key">
              <span>{{ gameMeta[key].mark }}</span><div><strong>{{ gameMeta[key].name }}</strong><small>{{ gameMeta[key].note }}</small></div>
            </button>
          </div>
          <div class="section-number">02</div><h2>Engagement rules</h2>
          <label class="field-label">MODE<select v-model="mode"><option v-for="item in modes" :key="item[0]" :value="item[0]">{{ item[1] }}</option></select></label>
          <label v-if="mode === 'local_vs_agent'" class="field-label">AGENT LEVEL<select v-model="difficulty"><option v-for="level in difficulties" :key="level" :value="level">{{ capitalize(level) }}</option></select></label>
          <button class="deploy" :disabled="connectionState !== 'online'" @click="startMatch">{{ mode.startsWith('online_') ? 'Enter queue' : 'Deploy match' }} <span>↗</span></button>
          <p class="fine-print">Commands are published as durable event envelopes. Board state remains authoritative in the game engine.</p>
        </aside>

        <section class="board-panel">
          <div class="board-heading">
            <div><p class="eyebrow">{{ displayGame(game).toUpperCase() }} THEATER</p><h2>{{ matchId ? 'Match active' : 'Board standby' }}</h2></div>
            <div class="turn-indicator"><small>TURN</small><strong>{{ turnLabel }}</strong></div>
          </div>
          <div :class="['board-wrap', game]">
            <div class="coordinates top" :style="{ '--size': boardSize }"><span v-for="n in boardSize" :key="n">{{ String.fromCharCode(64 + n) }}</span></div>
            <div class="board" :style="{ '--size': boardSize }">
              <button v-for="(cell, index) in board.flat()" :key="index" :class="['cell', { selected: selectedSquare?.row === Math.floor(index / boardSize) && selectedSquare?.col === index % boardSize }]" :disabled="!canPlay" @click="cellClick(Math.floor(index / boardSize), index % boardSize)">
                <span>{{ cell }}</span>
              </button>
            </div>
          </div>
          <div class="board-footer"><span><i></i>{{ latestEvent }}</span><code>{{ matchId ? matchId.slice(0, 13) : 'NO MATCH' }}</code></div>
        </section>

        <aside class="intel-panel">
          <nav class="panel-tabs">
            <button :class="{ active: activePanel === 'events' }" @click="activePanel = 'events'">Live</button>
            <button v-if="catalog.features.history" :class="{ active: activePanel === 'history' }" @click="openPanel('history')">History</button>
            <button v-if="catalog.features.statistics" :class="{ active: activePanel === 'stats' }" @click="openPanel('stats')">Stats</button>
            <button v-if="catalog.features.leaderboard" :class="{ active: activePanel === 'leaderboard' }" @click="openPanel('leaderboard')">Ranks</button>
          </nav>
          <div v-if="activePanel === 'events'" class="event-list">
            <article v-for="event in events" :key="event.id" :class="event.kind"><time>{{ event.time }}</time><div><strong>{{ event.label }}</strong><p>{{ event.detail }}</p></div></article>
            <div v-if="!events.length" class="empty">No field events recorded.</div>
          </div>
          <div v-else-if="activePanel === 'history'" class="data-list">
            <article v-for="item in history" :key="item.match_id"><span>{{ displayGame(item.game_type) }}</span><strong>{{ item.outcome?.replaceAll('_', ' ') }}</strong><small>{{ new Date(item.finished_at).toLocaleDateString() }} · {{ item.move_count }} moves</small></article>
            <div v-if="!history.length" class="empty">No completed operations.</div>
          </div>
          <div v-else-if="activePanel === 'stats'" class="stat-grid">
            <article v-for="item in stats" :key="item.game_type"><small>{{ displayGame(item.game_type) }}</small><strong>{{ item.current_elo }}</strong><span>ELO · {{ Math.round(item.win_rate * 100) }}% wins</span><p>{{ item.wins }}W / {{ item.losses }}L / {{ item.draws }}D</p></article>
            <div v-if="!stats.length" class="empty">No statistics returned.</div>
          </div>
          <div v-else class="rank-list">
            <article v-for="item in leaderboard" :key="item.user_id"><b>{{ String(item.rank).padStart(2, '0') }}</b><span>{{ item.username }}<small>{{ item.games_played }} matches</small></span><strong>{{ item.elo }}</strong></article>
            <div v-if="!leaderboard.length" class="empty">No rankings returned.</div>
          </div>
        </aside>
      </section>
      <section v-else class="loading-state"><div class="loader"></div><p>Establishing theater link...</p></section>
    </main>

    <div v-if="authOpen" class="modal-backdrop" @click.self="authOpen = false">
      <form class="auth-card" @submit.prevent="submitAuth">
        <button type="button" class="close" @click="authOpen = false">×</button><p class="eyebrow">SECURE ACCESS</p><h2>{{ authMode === 'login' ? 'Operator sign in' : 'Create operator' }}</h2>
        <label>CALLSIGN<input v-model.trim="authForm.username" minlength="3" maxlength="32" autocomplete="username" required /></label>
        <label v-if="authMode === 'register'">EMAIL <span>(OPTIONAL)</span><input v-model.trim="authForm.email" type="email" autocomplete="email" /></label>
        <label>PASSCODE<input v-model="authForm.password" type="password" minlength="8" autocomplete="current-password" required /></label>
        <p v-if="authError" class="auth-error">{{ authError }}</p>
        <button class="deploy" type="submit">{{ authMode === 'login' ? 'Authenticate' : 'Register' }}</button>
        <button type="button" class="switch-auth" @click="authMode = authMode === 'login' ? 'register' : 'login'; authError = ''">{{ authMode === 'login' ? 'Need an operator account?' : 'Already registered?' }}</button>
      </form>
    </div>
  </div>
</template>
