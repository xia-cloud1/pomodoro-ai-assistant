<template>
	<view class="page">
		<view class="my-rank-card">
			<text class="my-rank">{{ t('myRank', { n: data.myRank || '-' }) }}</text>
		</view>
		<view v-for="r in data.list" :key="r.userId" :class="['row', r.isMe ? 'me' : '', r.rank <= 3 ? 'top' : '']">
			<text class="rk" :class="'rk-' + r.rank">{{ rankIcon(r.rank) }}</text>
			<text class="nm">{{ r.nickname || r.username }}</text>
			<text class="lv">Lv.{{ r.level }}</text>
			<text class="pt">{{ r.points }}</text>
		</view>
		<view v-if="!data.list || data.list.length === 0" class="empty">🏆 {{ t('emptyRank') }}</view>
	</view>
</template>

<script>
	import { getRank } from '../../api/rank.js'

	export default {
		data() {
			return { data: {} }
		},
		onLoad() {
			getRank(20).then((d) => { this.data = d || {} }).catch(() => {})
		},
		methods: {
			rankIcon(rank) {
				return rank === 1 ? '🥇' : rank === 2 ? '🥈' : rank === 3 ? '🥉' : String(rank)
			}
		}
	}
</script>

<style>
	.page {
		min-height: 100vh;
		background: var(--bg);
		padding: 30rpx 30rpx 60rpx;
	}
	.my-rank-card {
		background-color: var(--primary);
		background-image: linear-gradient(135deg, #ff8a5c 0%, #f25a4a 100%);
		border-radius: 28rpx;
		padding: 32rpx 30rpx;
		margin-bottom: 24rpx;
		box-shadow: 0 12rpx 28rpx rgba(242, 90, 74, 0.28);
	}
	.my-rank {
		font-size: 30rpx;
		color: #ffffff;
		font-weight: bold;
	}
	.row {
		display: flex;
		align-items: center;
		background: var(--card);
		border-radius: 24rpx;
		padding: 26rpx 28rpx;
		margin-bottom: 16rpx;
		box-shadow: var(--shadow-sm);
	}
	.row.me {
		border: 2rpx solid var(--primary);
		background: var(--primary-light);
	}
	.rk {
		width: 64rpx;
		font-size: 30rpx;
		font-weight: bold;
		color: var(--text3);
	}
	.rk-1, .rk-2, .rk-3 {
		font-size: 40rpx;
	}
	.nm {
		flex: 1;
		font-size: 30rpx;
		color: var(--text);
		font-weight: bold;
		overflow: hidden;
		text-overflow: ellipsis;
		white-space: nowrap;
	}
	.lv {
		font-size: 22rpx;
		color: var(--primary);
		background: var(--primary-light);
		padding: 4rpx 14rpx;
		border-radius: 20rpx;
		margin-right: 20rpx;
	}
	.row.me .lv {
		background: var(--card);
	}
	.pt {
		font-size: 30rpx;
		color: var(--accent);
		font-weight: bold;
	}
	.empty {
		text-align: center;
		color: var(--text3);
		margin-top: 200rpx;
		font-size: 28rpx;
	}
</style>
