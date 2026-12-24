<template>
	<view class="page">
		<view class="topbar">
			<view class="title-block">
				<text class="title">{{ t('taskTitle') }}</text>
				<text class="subtitle">{{ t('filterPending') }} {{ pendingCount }}</text>
			</view>
			<view class="bar-actions">
				<text class="manage" @click="showTagMgr = true">{{ t('manageTags') }}</text>
				<text class="add" @click="showCreate = true">+ {{ t('newTask') }}</text>
			</view>
		</view>

		<!-- 状态筛选：全部 / 待办 / 已完成 -->
		<view class="filters">
			<text v-for="f in filterTabs" :key="f.k" :class="['filter-tab', filter === f.k ? 'on' : '']"
				@click="filter = f.k">{{ f.label }} {{ f.count }}</text>
		</view>

		<!-- 卡片只负责展示与抛事件，数据与接口都在本页，改动完统一在这里 load() -->
		<task-card v-for="item in visibleTasks" :key="item.id" :task="item" :expanded="!!expanded[item.id]"
			:children="childrenMap[item.id] || []" :sub-title="subTitles[item.id] || ''" @remove="remove"
			@done="done" @checkin="checkin" @toggle-children="toggleChildren" @pick-tags="openTagPick"
			@add-subtask="addSubtask" @focus="focusTask" @sub-title-change="subTitles[item.id] = $event" />

		<view v-if="!loading && visibleTasks.length === 0" class="empty">
			<text class="empty-icon">🍅</text>
			<text class="empty-text">{{ tasks.length === 0 ? t('emptyTask') : t('emptyHistory') }}</text>
		</view>

		<task-create-dialog :show="showCreate" :tags="tags" @close="showCreate = false" @created="onCreated" />

		<task-tags-dialog :show="showTagPick" :tags="tags" :task-id="pickTaskId" :selected-ids="pickTagIds"
			@close="showTagPick = false" @saved="onTagsSaved" />

		<tag-manager-dialog :show="showTagMgr" :tags="tags" @close="showTagMgr = false" @changed="load" />
	</view>
</template>

<script>
	import { listTask, createTask, updateTask, deleteTask, checkinTask, getTaskChildren } from '../../api/task.js'
	import { listTag } from '../../api/tag.js'

	export default {
		data() {
			return {
				tasks: [],
				tags: [],
				loading: false,
				filter: 'all',
				showCreate: false,
				showTagPick: false,
				showTagMgr: false,
				pickTaskId: null,
				pickTagIds: [],
				expanded: {},
				childrenMap: {},
				subTitles: {}
			}
		},
		computed: {
			pendingCount() {
				return this.tasks.filter((item) => item.status !== 2).length
			},
			doneCount() {
				return this.tasks.filter((item) => item.status === 2).length
			},
			filterTabs() {
				return [
					{ k: 'all', label: this.t('filterAll'), count: this.tasks.length },
					{ k: 'pending', label: this.t('filterPending'), count: this.pendingCount },
					{ k: 'done', label: this.t('filterDone'), count: this.doneCount }
				]
			},
			// 未完成在前、已完成沉底；再按筛选条件过滤
			visibleTasks() {
				const sorted = this.tasks.slice().sort((a, b) => (a.status === 2 ? 1 : 0) - (b.status === 2 ? 1 : 0))
				if (this.filter === 'pending') return sorted.filter((item) => item.status !== 2)
				if (this.filter === 'done') return sorted.filter((item) => item.status === 2)
				return sorted
			}
		},
		onShow() {
			if (!uni.getStorageSync('accessToken')) {
				uni.reLaunch({ url: '/pages/login/login' })
				return
			}
			this.load()
		},
		methods: {
			load() {
				this.loading = true
				listTag().then((d) => { this.tags = d || [] }).catch(() => {})
				listTask({ pageNum: 1, pageSize: 50, topLevel: true })
					.then((data) => {
						this.tasks = data.records || []
						// 已展开的任务同步刷新子任务，避免新增后显示旧数据
						Object.keys(this.expanded).forEach((id) => {
							if (this.expanded[id]) this.loadChildren(id)
						})
					})
					.catch(() => {})
					.finally(() => { this.loading = false })
			},
			onCreated() {
				this.showCreate = false
				this.load()
			},
			// 单任务改标签：用已有 tags 预填选中项，实际提交在弹窗里
			openTagPick(item) {
				this.pickTaskId = item.id
				this.pickTagIds = (item.tags || []).map((tg) => tg.id)
				this.showTagPick = true
			},
			onTagsSaved() {
				this.showTagPick = false
				this.load()
			},
			done(item) {
				if (item.status === 2) return
				updateTask(item.id, { status: 2 })
					.then((d) => {
						if (d && d.queued) {
							// 离线：本地先标记完成，联网后自动同步
							item.status = 2
							uni.showToast({ title: this.t('offlineQueued'), icon: 'none' })
							return
						}
						this.load()
					})
					.catch(() => {})
			},
			// 点任务标题：跳到专注页并预选该任务（番茄 ToDo 的「从待办开始专注」）
			focusTask(item) {
				if (item.status === 2) return
				uni.setStorageSync('focusTaskId', item.id)
				uni.showToast({ title: this.t('focusPicked'), icon: 'none' })
				uni.switchTab({ url: '/pages/index/index' })
			},
			remove(item) {
				uni.showModal({
					title: this.t('deleteTaskTitle'),
					content: this.t('deleteTaskContent', { title: item.title }),
					success: (res) => {
						if (!res.confirm) return
						deleteTask(item.id)
							.then(() => { this.load() })
							.catch(() => {})
					}
				})
			},
			checkin(item) {
				checkinTask(item.id)
					.then((d) => {
						if (d && d.queued) {
							// 离线：本地先累加连续次数，联网后自动同步
							item.streakCount = (item.streakCount || 0) + 1
							uni.showToast({ title: this.t('offlineQueued'), icon: 'none' })
							return
						}
						uni.showToast({ title: this.t('taskCheckedIn'), icon: 'none' })
						this.load()
					})
					.catch(() => {})
			},
			toggleChildren(item) {
				const open = !this.expanded[item.id]
				this.expanded[item.id] = open
				if (open) {
					if (this.subTitles[item.id] === undefined) this.subTitles[item.id] = ''
					if (!this.childrenMap[item.id]) this.loadChildren(item.id)
				}
			},
			loadChildren(id) {
				getTaskChildren(id)
					.then((list) => { this.childrenMap[id] = list || [] })
					.catch(() => {})
			},
			addSubtask(item) {
				const title = (this.subTitles[item.id] || '').trim()
				if (!title) {
					uni.showToast({ title: this.t('needTaskTitle'), icon: 'none' })
					return
				}
				createTask({ title, parentId: item.id })
					.then(() => {
						this.subTitles[item.id] = ''
						uni.showToast({ title: this.t('created'), icon: 'none' })
						this.load()
					})
					.catch(() => {})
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
	.topbar {
		display: flex;
		justify-content: space-between;
		align-items: center;
		margin-bottom: 24rpx;
	}
	.title-block {
		display: flex;
		flex-direction: column;
	}
	.title {
		font-size: 44rpx;
		font-weight: bold;
		color: var(--text);
		line-height: 1.2;
	}
	.subtitle {
		font-size: 24rpx;
		color: var(--text3);
		margin-top: 6rpx;
	}
	.bar-actions {
		display: flex;
		align-items: center;
	}
	.manage {
		font-size: 26rpx;
		color: var(--text2);
		background: var(--card);
		padding: 12rpx 24rpx;
		border-radius: 32rpx;
		margin-right: 16rpx;
		box-shadow: var(--shadow-sm);
	}
	.add {
		font-size: 26rpx;
		color: #ffffff;
		font-weight: bold;
		background-color: var(--primary);
		background-image: linear-gradient(135deg, #ff8a5c 0%, #f25a4a 100%);
		padding: 12rpx 26rpx;
		border-radius: 32rpx;
		box-shadow: 0 8rpx 20rpx rgba(242, 90, 74, 0.28);
	}
	.filters {
		display: flex;
		background: var(--card);
		border-radius: 36rpx;
		padding: 8rpx;
		margin-bottom: 24rpx;
		box-shadow: var(--shadow-sm);
	}
	.filter-tab {
		flex: 1;
		text-align: center;
		font-size: 26rpx;
		color: var(--text2);
		padding: 14rpx 0;
		border-radius: 28rpx;
	}
	.filter-tab.on {
		color: #ffffff;
		font-weight: bold;
		background-color: var(--primary);
		background-image: linear-gradient(135deg, #ff8a5c 0%, #f25a4a 100%);
	}
	.empty {
		display: flex;
		flex-direction: column;
		align-items: center;
		margin-top: 180rpx;
	}
	.empty-icon {
		font-size: 96rpx;
		opacity: 0.7;
		margin-bottom: 20rpx;
	}
	.empty-text {
		text-align: center;
		color: var(--text3);
		font-size: 28rpx;
		line-height: 1.6;
		padding: 0 60rpx;
	}
</style>
