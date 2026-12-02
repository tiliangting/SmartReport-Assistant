const WEEKDAY_CN = ['周日', '周一', '周二', '周三', '周四', '周五', '周六']

function pad(n) {
  return n < 10 ? '0' + n : '' + n
}

function formatDate(d) {
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`
}

function parseDate(str) {
  const parts = str.split('-').map(Number)
  return new Date(parts[0], parts[1] - 1, parts[2])
}

function addDays(d, n) {
  const r = new Date(d)
  r.setDate(r.getDate() + n)
  return r
}

function getMonday(d) {
  const r = new Date(d)
  const diff = (r.getDay() + 6) % 7 // 周一为 0
  r.setDate(r.getDate() - diff)
  return r
}

function weekLabel(monday) {
  const sunday = addDays(monday, 6)
  return `${pad(monday.getMonth() + 1)}-${pad(monday.getDate())} ~ ${pad(sunday.getMonth() + 1)}-${pad(sunday.getDate())}`
}

function weekdayCN(d) {
  return WEEKDAY_CN[d.getDay()]
}

function todayStr() {
  return formatDate(new Date())
}

module.exports = { formatDate, parseDate, addDays, getMonday, weekLabel, weekdayCN, todayStr }
