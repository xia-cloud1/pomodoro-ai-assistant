<template>
	<view class="page">
		<!-- 今日概览：渐变主卡片 -->
		<view class="card today">
			<view class="today-item">
				<text class="num">{{ today.completedCount || 0 }}</text>
				<text class="lbl">{{ t('completedPomodoros') }}</text>
			</view>
			<view class="today-item">
				<text class="num">{{ today.totalMinutes || 0 }}</text>
				<text class="lbl">{{ t('focusMinutes') }}</text>
			</view>
			<view class="today-item">
				<text class="num">{{ today.focusScore || 0 }}</text>
				<text class="lbl">{{ t('focusScore') }}</text>
			</view>
		</view>

		<!-- 月报表 -->
		<view class="card">
			<view class="sec-head">
				<text class="sec-title no-margin">{{ t('monthlyReport') }}</text>
				<view class="month-nav">
					<text class="nav-btn" @click="changeMonth(-1)">‹</text>
					<text class="month-label">{{ reportYear }}-{{ pad(reportMonth) }}</text>
					<text class="nav-btn" @click="changeMonth(1)">›</text>
				</view>
			</view>
			<view class="report-grid">
				<view class="rg-item">
					<text class="rg-num">{{ report.completedCount || 0 }}</text>
					<text class="rg-lbl">{{ t('completedPomodoros') }}</text>
				</view>
				<view class="rg-item">
					<text class="rg-num">{{ report.totalMinutes || 0 }}</text>
					<text class="rg-lbl">{{ t('focusMinutes') }}</text>
				</view>
				<view class="rg-item">
					<text class="rg-num">{{ report.activeDays || 0 }}</text>
					<text class="rg-lbl">{{ t('reportActiveDays') }}</text>
				</view>
				<view class="rg-item">
					<text class="rg-num">{{ report.avgFocusScore || 0 }}</text>
					<text class="rg-lbl">{{ t('focusScore') }}</text>
				</view>
			</view>
			<view class="report-sub">
				<text class="report-line">✅ {{ t('reportCompletionRate') }}: {{ report.completionRate || 0 }}%</text>
				<text v-if="report.bestDay && report.bestDay.date" class="report-line">🏆 {{ t('reportBestDay') }}: {{ report.bestDay.date }} · {{ report.bestDay.count }}</text>
			</view>
			<view v-if="report.dailyBreakdown && report.dailyBreakdown.length" class="report-chart">
				<view v-for="d in report.dailyBreakdown" :key="d.date" class="rc-col">
					<view class="rc-bar" :style="{ height: reportBarHeight(d.completedCount) }"></view>
				</view>
			</view>
		</view>

		<view class="card">
			<text class="sec-title">{{ t('heatmapTitle') }}</text>
			<view class="heatmap">
				<view v-for="c in heatmap" :key="c.date" class="cell" :style="{ background: heatColor(c.count) }"></view>
			</view>
			<view class="heat-legend">
				<text class="hl-text">少</text>
				<view class="hl-cell" :style="{ background: heatColor(0) }"></view>
				<view class="hl-cell" :style="{ background: heatColor(1) }"></view>
				<view class="hl-cell" :style="{ background: heatColor(2) }"></view>
				<view class="hl-cell" :style="{ background: heatColor(3) }"></view>
				<view class="hl-cell" :style="{ background: heatColor(4) }"></view>
				<text class="hl-text">多</text>
			</view>
		</view>

		<view class="card">
			<text class="sec-title">{{ t('hourDistTitle') }}</text>
			<view v-for="h in hours" :key="h.hour" class="hour-row">
				<text class="hour" :class="{ 'hour-top': h.count > 0 && h.count === maxHourCount }">{{ t('hourSuffix', { h: h.hour }) }}</text>
				<view class="bar-bg">
					<view class="bar" :class="{ 'bar-top': h.count > 0 && h.count === maxHourCount }" :style="{ width: barWidth(h.count) }"></view>
				</view>
				<text class="cnt">{{ h.count }}</text>
			</view>
		</view>

		<!-- 番茄记录 -->
		<view class="card">
			<view class="sec-head">
				<text class="sec-title no-margin">{{ t('pomodoroHistory') }}</text>
				<text class="export-btn" @click="doExport">{{ t('exportCsv') }}</text>
			</view>
			<view v-for="r in history" :key="r.id" class="hist-row">
				<view class="hist-dot" :style="{ background: statusColor(r.status) }"></view>
				<view class="hist-main">
					<text class="hist-title">{{ historyTitle(r) }}</text>
					<text class="hist-time">{{ formatTime(r.startTime) }}</text>
				</view>
				<view class="hist-right">
					<text class="hist-status" :style="{ color: statusColor(r.status) }">{{ statusName(r.status) }}</text>
					<text class="hist-dur">{{ durationText(r) }}</text>
				</view>
			</view>
			<view v-if="!history.length" class="hist-empty">{{ t('emptyHistory') }}</view>
			<view v-if="historyPage < historyPages" class="load-more" @click="loadMore">{{ t('loadMore') }}</view>
		</view>
	</view>
</template>

<script>
	import { getDailyStat, getHeatmap, getHourDistribution, getReport } from '../../api/stat.js'
	import { pagePomodoro } from '../../api/pomodoro.js'
	import { listTask } from '../../api/task.js'
	import { exportPomodoroCsv } from '../../api/export.js'

	export default {
		data() {
			return {
				today: {},
				heatmap: [],
				hours: [],
				maxHourCount: 1,
				report: {},
				reportYear: 0,
				reportMonth: 0,
				history: [],
				historyPage: 1,
				historyPages: 0,
				taskTitleMap: {}
			}
		},
		computed: {
			maxReportDay() {
				const list = (this.report && this.report.dailyBreakdown) || []
				return Math.max(1, ...list.map((d) => d.completedCount || 0))
			}
		},
		onShow() {
			if (!uni.getStorageSync('accessToken')) {
				uni.reLaunch({ url: '/pages/login/login' })
				return
			}
			if (!this.reportYear) {
				const now = new Date()
				this.reportYear = now.getFullYear()
				this.reportMonth = now.getMonth() + 1
			}
			this.load()
		},
		methods: {
			load() {
				getDailyStat().then((d) => { this.today = d || {} }).catch(() => {})
				getHeatmap().then((d) => { this.heatmap = d || [] }).catch(() => {})
				getHourDistribution().then((d) => {
					this.hours = (d || []).slice().sort((a, b) => a.hour - b.hour)
					this.maxHourCount = Math.max(1, ...this.hours.map((h) => h.count))
				}).catch(() => {})
				this.loadReport()
				this.loadTaskTitles()
				this.loadHistory(1)
			},
			loadReport() {
				getReport(this.reportYear, this.reportMonth)
					.then((d) => { this.report = d || {} })
					.catch(() => {})
			},
			changeMonth(delta) {
				const d = new Date(this.reportYear, this.reportMonth - 1 + delta, 1)
				this.reportYear = d.getFullYear()
				this.reportMonth = d.getMonth() + 1
				this.loadReport()
			},
			pad(n) {
				return n < 10 ? '0' + n : '' + n
			},
			reportBarHeight(c) {
				return Math.max(4, Math.round(((c || 0) / this.maxReportDay) * 96)) + 'rpx'
			},
			loadTaskTitles() {
				listTask({ pageNum: 1, pageSize: 100 })
					.then((d) => {
						const map = {}
						;(d.records || []).forEach((task) => { map[task.id] = task.title })
						this.taskTitleMap = map
					})
					.catch(() => {})
			},
			loadHistory(page) {
				pagePomodoro({ pageNum: page, pageSize: 10 })
					.then((d) => {
						this.historyPage = Number(d.pageNum) || page
						this.historyPages = Number(d.pages) || 0
						const records = d.records || []
						this.history = page === 1 ? records : this.history.concat(records)
					})
					.catch(() => {})
			},
			loadMore() {
				if (this.historyPage < this.historyPages) this.loadHistory(this.historyPage + 1)
			},
			historyTitle(r) {
				return (r.taskId && this.taskTitleMap[r.taskId]) ? this.taskTitleMap[r.taskId] : this.t('noTask')
			},
			formatTime(t) {
				if (!t) return ''
				return String(t).replace('T', ' ').slice(5, 16)
			},
			durationText(r) {
				if (r.status === 'RUNNING') return '--'
				const min = Math.round((r.duration || 0) / 60)
				return Math.max(1, min) + ' ' + this.t('minutesUnit')
			},
			statusName(s) {
				const keys = { RUNNING: 'statusRunning', COMPLETED: 'statusCompleted', INTERRUPTED: 'statusInterrupted' }
				return keys[s] ? this.t(keys[s]) : s
			},
			statusColor(s) {
				return { RUNNING: 'var(--primary)', COMPLETED: 'var(--success)', INTERRUPTED: 'var(--danger)' }[s] || 'var(--text3)'
			},
			doExport() {
				exportPomodoroCsv()
					.then(() => { uni.showToast({ title: this.t('csvExported'), icon: 'none' }) })
					.catch(() => { uni.showToast({ title: this.t('exportFailed'), icon: 'none' }) })
			},
			heatColor(c) {
				if (!c || c === 0) return 'var(--fill)'
				if (c === 1) return '#ffd6cf'
				if (c === 2) return '#ffaa9c'
				if (c === 3) return '#ff7d6b'
				return '#e8503e'
			},
			barWidth(c) {
				return Math.round((c / this.maxHourCount) * 100) + '%'
			}
		}
	}
</script>

<style>
	.page {
		min-height: 100vh;
		background: var(--bg);
		padding: 30rpx 30rpx 150rpx;
	}
	.card {
		background: var(--card);
		border-radius: 28rpx;
		padding: 30rpx;
		margin-bottom: 24rpx;
		box-shadow: var(--shadow-sm);
	}
	.today {
		display: flex;
		justify-content: space-around;
		padding: 40rpx 20rpx;
		background-color: var(--primary);
		background-image: linear-gradient(135deg, #ff8a5c 0%, #f25a4a 100%);
		box-shadow: 0 14rpx 32rpx rgba(242, 90, 74, 0.28);
	}
	.today-item {
		display: flex;
		flex-direction: column;
		align-items: center;
		flex: 1;
	}
	.num {
		font-size: 56rpx;
		font-weight: bold;
		color: #ffffff;
		line-height: 1.2;
	}
	.lbl {
		font-size: 24rpx;
		color: rgba(255, 255, 255, 0.86);
		margin-top: 8rpx;
	}
	.sec-title {
		font-size: 30rpx;
		font-weight: bold;
		color: var(--text);
		display: block;
		margin-bottom: 24rpx;
	}
	.heatmap {
		display: flex;
		flex-wrap: wrap;
		gap: 8rpx;
	}
	.cell {
		width: 22rpx;
		height: 22rpx;
		border-radius: 6rpx;
	}
	.heat-legend {
		display: flex;
		align-items: center;
		justify-content: flex-end;
		gap: 8rpx;
		margin-top: 20rpx;
	}
	.hl-text {
		font-size: 22rpx;
		color: var(--text3);
	}
	.hl-cell {
		width: 20rpx;
		height: 20rpx;
		border-radius: 5rpx;
	}
	.hour-row {
		display: flex;
		align-items: center;
		margin-bottom: 14rpx;
	}
	.hour {
		width: 84rpx;
		font-size: 24rpx;
		color: var(--text2);
	}
	.hour-top {
		color: var(--primary);
		font-weight: bold;
	}
	.bar-bg {
		flex: 1;
		height: 20rpx;
		background: var(--fill);
		border-radius: 10rpx;
		overflow: hidden;
	}
	.bar {
		height: 100%;
		background: var(--primary);
		opacity: 0.55;
		border-radius: 10rpx;
		transition: width 0.3s ease;
	}
	.bar-top {
		opacity: 1;
		background-color: var(--primary);
		background-image: linear-gradient(90deg, #ff9f7a 0%, #f25a4a 100%);
	}
	.cnt {
		width: 60rpx;
		text-align: right;
		font-size: 24rpx;
		color: var(--text3);
	}
	.sec-head {
		display: flex;
		justify-content: space-between;
		align-items: center;
		margin-bottom: 24rpx;
	}
	.sec-title.no-margin {
		margin-bottom: 0;
	}
	.month-nav {
		display: flex;
		align-items: center;
		background: var(--bg);
		border-radius: 28rpx;
		padding: 4rpx 8rpx;
	}
	.nav-btn {
		font-size: 34rpx;
		color: var(--primary);
		padding: 0 16rpx;
		line-height: 1.2;
	}
	.month-label {
		font-size: 26rpx;
		color: var(--text2);
		font-weight: bold;
		padding: 0 8rpx;
	}
	.report-grid {
		display: flex;
		justify-content: space-between;
		gap: 16rpx;
	}
	.rg-item {
		display: flex;
		flex-direction: column;
		align-items: center;
		flex: 1;
		background: var(--bg);
		border-radius: 20rpx;
		padding: 20rpx 0;
	}
	.rg-num {
		font-size: 38rpx;
		font-weight: bold;
		color: var(--primary);
	}
	.rg-lbl {
		font-size: 20rpx;
		color: var(--text3);
		margin-top: 6rpx;
		text-align: center;
	}
	.report-sub {
		display: flex;
		flex-direction: column;
		margin-top: 20rpx;
	}
	.report-line {
		font-size: 24rpx;
		color: var(--text3);
		margin-top: 6rpx;
	}
	.report-chart {
		display: flex;
		align-items: flex-end;
		gap: 4rpx;
		height: 100rpx;
		margin-top: 24rpx;
		padding-bottom: 2rpx;
		border-bottom: 2rpx solid var(--border-light);
	}
	.rc-col {
		flex: 1;
		display: flex;
		align-items: flex-end;
		height: 100%;
	}
	.rc-bar {
		width: 100%;
		background-color: var(--primary);
		background-image: linear-gradient(180deg, #ff9f7a 0%, #f25a4a 100%);
		border-radius: 4rpx 4rpx 0 0;
		opacity: 0.85;
	}
	.export-btn {
		font-size: 24rpx;
		color: var(--primary);
		background: var(--primary-light);
		padding: 10rpx 24rpx;
		border-radius: 28rpx;
		font-weight: bold;
	}
	.hist-row {
		display: flex;
		align-items: center;
		padding: 20rpx 0;
		border-bottom: 1rpx solid var(--border-light);
	}
	.hist-dot {
		width: 14rpx;
		height: 14rpx;
		border-radius: 50%;
		margin-right: 16rpx;
		flex-shrink: 0;
	}
	.hist-main {
		display: flex;
		flex-direction: column;
		flex: 1;
		overflow: hidden;
	}
	.hist-title {
		font-size: 28rpx;
		color: var(--text);
		font-weight: bold;
		overflow: hidden;
		text-overflow: ellipsis;
		white-space: nowrap;
	}
	.hist-time {
		font-size: 22rpx;
		color: var(--text4);
		margin-top: 4rpx;
	}
	.hist-right {
		display: flex;
		flex-direction: column;
		align-items: flex-end;
		margin-left: 20rpx;
	}
	.hist-status {
		font-size: 24rpx;
		font-weight: bold;
	}
	.hist-dur {
		font-size: 22rpx;
		color: var(--text3);
		margin-top: 4rpx;
	}
	.hist-empty {
		font-size: 26rpx;
		color: var(--text4);
		text-align: center;
		padding: 30rpx 0;
	}
	.load-more {
		font-size: 26rpx;
		color: var(--primary);
		text-align: center;
		padding-top: 24rpx;
		font-weight: bold;
	}
</style>
