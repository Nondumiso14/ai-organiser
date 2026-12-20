<script setup>
import { ref, computed, onMounted } from 'vue'
import { addNote, getTasks, updateTask, deleteTask, planDay } from './api.js'

// ---------- state (data the page remembers) ----------
const title = ref('')
const notes = ref('')
const loading = ref(false)
const error = ref('')
const lastResult = ref(null) // summary + tasks from the most recent note
const tasks = ref([])
const filter = ref('todo') // todo | overdue | week | done | all
const sortBy = ref('due') // due | priority

// Dates as YYYY-MM-DD in the user's own time zone (toISOString would use UTC)
const localISO = (d) => d.toLocaleDateString('en-CA')
const today = localISO(new Date())
const inAWeek = localISO(new Date(Date.now() + 7 * 864e5))
const priorityRank = { high: 0, medium: 1, low: 2 }

// ---------- load and change data ----------
async function loadTasks() {
  try {
    tasks.value = await getTasks()
  } catch (e) {
    error.value = 'Could not reach the backend. Is uvicorn running? ' + e.message
  }
}

async function organise() {
  if (!notes.value.trim()) {
    error.value = 'Paste some notes first.'
    return
  }
  loading.value = true
  error.value = ''
  try {
    lastResult.value = await addNote(title.value, notes.value)
    notes.value = ''
    title.value = ''
    await loadTasks()
  } catch (e) {
    error.value = e.message
  } finally {
    loading.value = false
  }
}

async function save(task, changes) {
  Object.assign(task, await updateTask(task.id, changes))
}

async function remove(task) {
  await deleteTask(task.id)
  tasks.value = tasks.value.filter((t) => t.id !== task.id)
}

function editOwner(task) {
  const name = window.prompt('Who owns this task?', task.owner || '')
  if (name !== null) save(task, { owner: name.trim() || null })
}

// ---------- Plan my day (the creative twist) ----------
const plan = ref(null)
const planning = ref(false)
const hours = ref(6)
const focus = ref('')

async function runPlan() {
  planning.value = true
  error.value = ''
  try {
    plan.value = await planDay(hours.value, focus.value)
  } catch (e) {
    error.value = e.message
  } finally {
    planning.value = false
  }
}

async function finishPlanned(p) {
  const task = tasks.value.find((t) => t.id === p.id)
  if (task) await save(task, { done: true })
  plan.value.top_tasks = plan.value.top_tasks.filter((x) => x.id !== p.id)
}

// ---------- what to show ----------
const isOverdue = (t) => !t.done && t.due_date && t.due_date < today

const counts = computed(() => ({
  todo: tasks.value.filter((t) => !t.done).length,
  overdue: tasks.value.filter(isOverdue).length,
  week: tasks.value.filter((t) => !t.done && t.due_date && t.due_date <= inAWeek).length,
  done: tasks.value.filter((t) => t.done).length,
}))

const visibleTasks = computed(() => {
  let list = tasks.value.filter((t) => {
    if (filter.value === 'todo') return !t.done
    if (filter.value === 'overdue') return isOverdue(t)
    if (filter.value === 'week') return !t.done && t.due_date && t.due_date <= inAWeek
    if (filter.value === 'done') return t.done
    return true
  })
  return [...list].sort((a, b) => {
    if (sortBy.value === 'priority' && a.priority !== b.priority)
      return priorityRank[a.priority] - priorityRank[b.priority]
    // tasks with no date go last
    return (a.due_date || '9999') < (b.due_date || '9999') ? -1 : 1
  })
})

function dueLabel(t) {
  if (!t.due_date) return 'No date'
  if (t.due_date === today) return 'Today'
  return new Date(t.due_date).toLocaleDateString('en-ZA', { weekday: 'short', day: 'numeric', month: 'short' })
}

onMounted(loadTasks)
</script>

<template>
  <header>
    <h1>🗂️ AI Organiser</h1>
    <p>Paste messy notes. Get a summary and a task list that stays in one place.</p>
  </header>

  <!-- TOP: Plan my day -->
  <section class="card plan">
    <div class="plan-head">
      <h2>☀️ Plan my day</h2>
      <label class="muted">Hours free today <input type="number" v-model.number="hours" min="1" max="16" /></label>
      <input v-model="focus" placeholder="Focus on... (optional), e.g. studies" />
      <button @click="runPlan" :disabled="planning">{{ planning ? 'Planning...' : 'Plan my day' }}</button>
    </div>
    <div v-if="plan">
      <p>{{ plan.overview }}</p>
      <ol>
        <li v-for="p in plan.top_tasks" :key="p.id">
          <strong>{{ p.task }}</strong>
          <span class="muted"> · {{ dueLabel(p) }} · {{ p.priority }}</span>
          <div class="muted">{{ p.reason }}</div>
          <button class="small" @click="finishPlanned(p)">✓ Done</button>
        </li>
      </ol>
      <p v-if="plan.tip" class="muted">💡 {{ plan.tip }}</p>
    </div>
  </section>

  <main>
    <!-- LEFT: paste notes -->
    <section class="card">
      <h2>1. Paste your notes</h2>
      <input v-model="title" placeholder="Title (optional), e.g. Team meeting 19 Dec" />
      <textarea v-model="notes" rows="10" placeholder="Meeting notes, a voice-note transcript, anything messy..."></textarea>
      <button @click="organise" :disabled="loading">
        {{ loading ? 'Reading your notes...' : '✨ Organise my notes' }}
      </button>
      <p v-if="error" class="error">{{ error }}</p>

      <div v-if="lastResult" class="result">
        <h3>Summary</h3>
        <p>{{ lastResult.summary }}</p>
        <p class="muted">
          Found {{ lastResult.tasks.length }} action item(s).
          <span v-if="lastResult.tasks.length === 0">These notes had no tasks in them.</span>
        </p>
      </div>
    </section>

    <!-- RIGHT: all tasks from all notes -->
    <section class="card">
      <h2>2. Everything on your plate</h2>

      <div class="tabs">
        <button :class="{ active: filter === 'todo' }" @click="filter = 'todo'">To do ({{ counts.todo }})</button>
        <button :class="{ active: filter === 'overdue' }" @click="filter = 'overdue'">Overdue ({{ counts.overdue }})</button>
        <button :class="{ active: filter === 'week' }" @click="filter = 'week'">Due this week ({{ counts.week }})</button>
        <button :class="{ active: filter === 'done' }" @click="filter = 'done'">Done ({{ counts.done }})</button>
        <button :class="{ active: filter === 'all' }" @click="filter = 'all'">All</button>
      </div>

      <label class="muted">
        Sort by
        <select v-model="sortBy">
          <option value="due">Due date</option>
          <option value="priority">Priority</option>
        </select>
      </label>

      <p v-if="visibleTasks.length === 0" class="muted">Nothing here. 🎉</p>

      <ul class="tasks">
        <li v-for="t in visibleTasks" :key="t.id" :class="{ done: t.done }">
          <input type="checkbox" :checked="t.done" @change="save(t, { done: !t.done })" />
          <div class="body">
            <div class="task">{{ t.task }}</div>
            <div class="meta">
              <span class="chip" :class="{ warn: !t.owner }" @click="editOwner(t)" title="Click to change">
                👤 {{ t.owner || 'Unassigned' }}
              </span>
              <span class="chip" :class="{ danger: isOverdue(t) }" :title="t.due_text ? `From the notes: '${t.due_text}'` : ''">
                📅 {{ dueLabel(t) }}
              </span>
              <input type="date" :value="t.due_date" @change="save(t, { due_date: $event.target.value || null })" />
              <select :value="t.priority" @change="save(t, { priority: $event.target.value })" :class="t.priority">
                <option value="high">High</option>
                <option value="medium">Medium</option>
                <option value="low">Low</option>
              </select>
              <span class="muted">from "{{ t.note_title }}"</span>
            </div>
            <div v-if="t.warning" class="check">⚠️ Check: {{ t.warning }}</div>
          </div>
          <button class="link" @click="remove(t)" title="Delete">✕</button>
        </li>
      </ul>
    </section>
  </main>
</template>

