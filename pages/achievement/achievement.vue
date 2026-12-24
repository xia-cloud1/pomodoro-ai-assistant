<template>
	<view class="page">
		<view class="grid">
			<view v-for="a in list" :key="a.id" :class="['card', a.unlocked ? 'unlocked' : 'locked']">
				<view class="icon-wrap">
					<text class="icon">{{ a.icon || '🏆' }}</text>
				</view>
				<text class="name">{{ a.name }}</text>
				<text class="desc">{{ a.description }}</text>
				<text class="flag">{{ a.unlocked ? '✓ ' + t('unlocked') : t('locked') }}</text>
			</view>
		</view>
		<view v-if="list.length === 0" class="empty">🎖 {{ t('emptyAchievement') }}</view>
	</view>
</template>

<script>
	import { listAchievement } from '../../api/achievement.js'

	export default {
		data() {
			return { list: [] }
		},
		onLoad() {
			listAchievement().then((d) => { this.list = d || [] }).catch(() => {})
		}
	}
</script>

<style>
	.page {
		min-height: 100vh;
		background: var(--bg);
		padding: 30rpx 30rpx 60rpx;
	}
	.grid {
		display: flex;
		flex-wrap: wrap;
		justify-content: space-between;
	}
	.card {
		width: calc(50% - 10rpx);
		box-sizing: border-box;
		display: flex;
		flex-direction: column;
		align-items: center;
		background: var(--card);
		border-radius: 28rpx;
		padding: 32rpx 20rpx 26rpx;
		margin-bottom: 20rpx;
		box-shadow: var(--shadow-sm);
		border: 2rpx solid transparent;
	}
	.card.unlocked {
		border-color: rgba(242, 90, 74, 0.35);
		background-image: linear-gradient(180deg, rgba(255, 138, 92, 0.1) 0%, rgba(255, 255, 255, 0) 60%);
	}
	.card.locked {
		opacity: 0.55;
	}
	.icon-wrap {
		width: 104rpx;
		height: 104rpx;
		border-radius: 50%;
		background: var(--bg);
		display: flex;
		align-items: center;
		justify-content: center;
		margin-bottom: 16rpx;
	}
	.card.unlocked .icon-wrap {
		background: var(--primary-light);
	}
	.icon {
		font-size: 56rpx;
	}
	.name {
		font-size: 30rpx;
		font-weight: bold;
		color: var(--text);
		text-align: center;
	}
	.desc {
		font-size: 22rpx;
		color: var(--text3);
		margin-top: 8rpx;
		text-align: center;
		line-height: 1.5;
	}
	.flag {
		font-size: 22rpx;
		color: var(--primary);
		background: var(--primary-light);
		padding: 6rpx 20rpx;
		border-radius: 20rpx;
		margin-top: 16rpx;
		font-weight: bold;
	}
	.card.locked .flag {
		color: var(--text3);
		background: var(--fill);
	}
	.empty {
		text-align: center;
		color: var(--text3);
		margin-top: 200rpx;
		font-size: 28rpx;
	}
</style>
