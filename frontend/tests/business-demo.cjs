// Static examples for the isolated visual demo only.
module.exports = function businessDemo() {
  const segments = ['Mass', 'Affluent', 'Priority', 'SME']
  const products = ['Tiền gửi', 'Thẻ tín dụng', 'Vay mua nhà', 'Bảo hiểm']
  const customers = [
    'Nguyễn Ngọc Mai',
    'Trần Anh Tuấn',
    'Đỗ Thị Hạnh',
    'Lê Hoàng Nam',
    'Phạm Minh Khôi',
    'Vũ Ngọc Linh',
    'Hoàng Thảo Vy',
    'Bùi Quốc An',
  ].map((full_name, i) => ({
    full_name,
    cif: String(200001 + i),
    phone: '09•• ••• 0' + (20 + i),
    segment: segments[i % 4],
    branch_id: i % 2 ? 'HCM01' : 'HN01',
    rm_name: 'Nguyễn Minh Anh',
    total_assets: (i + 3) * 120000000,
    casa_balance: (i + 1) * 16000000,
    loan_remaining_balance: i * 50000000,
    care_label: i === 1 ? 'Cần xử lý' : 'Đã liên hệ',
    care_tone: i === 1 ? 'error' : 'success',
    event_label: i === 1 ? 'Sự cố thẻ' : 'Đáo hạn tiền gửi',
    event_tone: i === 1 ? 'error' : 'blue',
    last_interaction_date: '2026-12-19',
    next_best_offer: products[i % 4],
    ai_score: 87 - i,
  }))
  const months = Array.from({ length: 6 }, (_, i) => ({
    month: 'T' + (i + 7),
    deposit: 150 + i * 14,
    casa: 55 + i * 5,
    loan: 95 + i * 9,
    toi: 12 + i * 2,
    value: Math.round((100 * (55 + i * 5)) / (150 + i * 14)),
  }))
  const cards = (labels, values) =>
    labels.map((label, i) => ({
      label,
      key: String(i),
      value: values[i],
      delta: ['+3,2%', '+1,4%', '-0,6%', '+2,1%', '+4,3%', '-1'][i],
      compare: 'so với kỳ trước',
    }))
  const revenue = [45, 27, 18, 10]
  const opportunities = customers.map((c, i) => ({
    ...c,
    score: 96 - i * 4,
    priority: ['High', 'Medium', 'Low'][i % 3],
    product_kpi: products[i % 4],
    product_code: 'P' + i,
    driver: 'Lịch sử giao dịch',
    recommendation: c.next_best_offer,
  }))
  return {
    dashboard: {
      bank_kpis: cards(
        ['Tổng tài sản', 'Huy động', 'CASA', 'Dư nợ vay', 'TOI', 'Cảnh báo'],
        [398, 220, 80, 140, 22, 1],
      ).map((k, i) => ({
        ...k,
        key: ['aum', 'deposit', 'casa', 'loan', 'toi', 'alerts'][i],
        unit: i === 5 ? '' : 'tỷ',
      })),
      kpis: { total_customers: customers.length },
      kpi_trends_6m: months,
      casa_ratio_6m: months,
      region_summary: ['Miền Bắc', 'Miền Trung', 'Miền Nam'].map((region, i) => ({
        region,
        total_assets_bn: [168, 80, 150][i],
        delta: ['+2,4%', '-1,2%', '+3,1%'][i],
      })),
      nbo_dist: products.map((name) => ({ name, value: 2 })),
      segment_dist: segments.map((name) => ({ name, segment: name, value: 2 })),
      ai_insights: [
        {
          title: 'Chăm sóc khách hàng',
          desc: 'Một hồ sơ cần xử lý sự cố thẻ.',
          tone: 'warning',
          badge: 'Dịch vụ',
          cif: customers[1].cif,
        },
      ],
    },
    'ai-performance': {
      kpis: cards(
        ['Đề xuất AI', 'Đã liên hệ', 'Phản hồi', 'Đã chốt', 'Chuyển đổi', 'Doanh thu'],
        [120, 80, 42, 24, '20%', '100 tr'],
      ),
      funnel: ['Đề xuất AI', 'Đã liên hệ', 'Phản hồi', 'Đã chốt'].map((stage, i) => ({
        stage,
        value: [120, 80, 42, 24][i],
        percent: [100, 66.7, 35, 20][i],
      })),
      conversion_trend: months.map((m, i) => ({ label: m.month, value: [11, 14, 12, 16, 19, 20][i] })),
      total_revenue_bn: '0,10',
      revenue_by_product: products.map((name, i) => ({
        code: 'P' + i,
        name,
        revenue: revenue[i] * 1e6,
        percent: revenue[i],
      })),
      key_insights: [{ title: 'Tiền gửi dẫn đầu', desc: 'Chiếm 45% doanh thu từ đề xuất AI.', tone: 'info' }],
    },
    customers: {
      customers,
      total: customers.length,
      summary_kpis: cards(
        ['Khách hàng', 'Tổng tài sản', 'Priority', 'Đã liên hệ', 'Cần chăm sóc'],
        [8, '6,24 tỷ', 2, 7, 1],
      ).map((k, i) => ({
        ...k,
        tone: ['amber', 'green', 'blue', 'blue', 'red'][i],
        urgent: i === 4,
        delta: i === 4 ? 1 : k.delta,
      })),
    },
    ...Object.fromEntries(
      customers.map((profile) => [
        'customers/' + profile.cif,
        {
          profile,
          portfolio_summary: {
            total_value: profile.total_assets,
            total_delta: '+3,2%',
            casa_value: profile.casa_balance,
            casa_delta: '-0,6%',
            casa_trend_up: false,
            deposit_value: profile.total_assets - profile.casa_balance,
            loan_value: profile.loan_remaining_balance,
          },
          spending: {
            categories: products.map((name, i) => ({ name, percent: revenue[i] })),
            monthly_trend: [],
            top_merchants: [],
          },
        },
      ]),
    ),
    'rm-portfolio': {
      opportunity_queue: opportunities,
      kpi_targets: products.map((label, i) => ({
        label,
        key: 'P' + i,
        current: [32, 13, 22, 8][i] + ' tỷ',
        progress: [80, 65, 55, 40][i],
      })),
      business_opportunities: products.map((label, i) => ({
        label,
        key: 'P' + i,
        value: 2,
        sub: 'Khách hàng',
      })),
      today: {
        kpis: cards(['Cần xử lý', 'Đã hoàn thành', 'Đáo hạn', 'Cơ hội'], [3, 1, 1, 1]),
        counts: { all: 0, service: 0, maturity: 0, followup: 0, opportunity: 0, alert: 0 },
        suggested_focus: [],
        work_queue: [],
      },
    },
    leads: {
      leads: customers.map((c, i) => ({
        ...c,
        lead_id: 'LD-00' + (i + 1),
        product_name: c.next_best_offer,
        status: ['NEW', 'CONTACTED', 'CONVERTED', 'CLOSED'][i % 4],
        created_by: c.rm_name,
      })),
    },
  }
}
