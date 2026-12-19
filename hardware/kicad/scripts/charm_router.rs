use std::cmp::Ordering;
use std::collections::{BTreeMap, BinaryHeap, HashMap};
use std::env;
use std::fs::File;
use std::io::{BufRead, BufReader, BufWriter, Write};

// Grid: 0.0667 mm resolution (15 units per mm) over 40.5 x 51.0 mm -> 640 x 800
const SCALE: f64 = 15.0;
const NX: usize = 640;
const NY: usize = 820;
const NXY: usize = NX * NY;
// Routing layers: 0=F.Cu, 1=In2.Cu, 2=In3.Cu, 3=In4.Cu (sparse signal overflow outside RF/USB halos), 4=B.Cu, 5=In1.Cu (opt-in CHARM_ALLOW_IN1=1 sparse overflow outside RF/USB halos)
const NL: usize = 6;
static ALLOW_IN1: std::sync::atomic::AtomicBool = std::sync::atomic::AtomicBool::new(false);

#[inline]
fn fpk_bit(l: usize) -> u8 {
    if l == 5 { 1u8 << 6 } else { 1u8 << l }
}

#[inline]
fn layer_allowed(l: usize, net: &NetInfo) -> bool {
    let is_crit = net.is_rf
        || net.is_diff
        || matches!(net.name.as_str(), "+VBAT" | "+VSYS" | "VSYS_U8" | "MODEM_3V8_PRE" | "MODEM_VBAT" | "+3V3_REG" | "+VBUS" | "+VBUS_IN" | "+3V3" | "GND");
    if l == 3 && is_crit { return false; }
    if l == 5 {
        return !is_crit && ALLOW_IN1.load(std::sync::atomic::Ordering::Relaxed);
    }
    true
}
// JLCPCB 6L JLC06081H-3313 $0-surcharge free-tier IPC-4761 Type VII filled+capped+tented vias (0.20mm drill / 0.35mm pad = 0.075mm annular,
// strict >=0.254mm [10 mil] via-hole-to-Cu & hole-to-hole, >=0.30mm NPTH-to-Cu across all 6 layers)
const VIA_DIA: f64 = 0.35;
const VIA_DRILL: f64 = 0.20;
const VIA_R: f64 = VIA_DIA * 0.5;
const DRILL_R: f64 = VIA_DRILL * 0.5;
// Exact 10-mil (0.2540 mm) JLCPCB 6L hole-to-Cu & hole-to-hole (+0.0007mm >= +700nm margin over KiCad 1nm DRC;
// unlocks exact 6-cell [0.4000mm] 0.35/0.20mm-via-to-0.0904mm-track [0.2548mm gap] & 8-cell [0.5333mm] via-to-via [0.2583mm gap]!)
const HOLE_TO_CU: f64 = 0.2542;
const NPTH_TO_CU: f64 = 0.310;
const HOLE_TO_HOLE: f64 = 0.2550;

#[inline]
fn is_zero_via_crit(name: &str, is_rf: bool) -> bool {
    is_rf || matches!(
        name,
        "XTAL_P" | "XTAL_P_FLT" | "XTAL_N"
            | "GNSS_XREF" | "GNSS_TCXO_OUT"
            | "GNSS_RTC_I" | "GNSS_RTC_O"
            | "SW1_3V3" | "SW2_3V3" | "SW1_3V8" | "SW2_3V8"
    )
}

#[inline]
fn is_zero_via_net(net: &NetInfo, src_l: usize, dst_l: usize) -> bool {
    src_l == dst_l && is_zero_via_crit(net.name.as_str(), net.is_rf)
}

#[derive(Clone, Copy)]
struct Pad {
    net_id: u32,
    x1: f64,
    y1: f64,
    x2: f64,
    y2: f64,
    layer_mask: u8, // bit 0=F.Cu..bit 4=B.Cu, 0x1F=THT
    clr: f64,
}

#[derive(Clone)]
struct Port {
    gx: i32,
    gy: i32,
    layer: usize,
}

#[derive(Clone)]
struct NetInfo {
    id: u32,
    name: String,
    width: f64,
    clearance: f64,
    is_rf: bool,
    is_power: bool,
    is_diff: bool,
    plane_box: Option<(i32, i32, i32, i32)>,
    plane_excl: Vec<(i32, i32, i32, i32)>,
}

#[derive(Clone, Copy)]
struct Seg {
    x1: i32,
    y1: i32,
    x2: i32,
    y2: i32,
    layer: usize,
    net_id: u32,
    width: f64,
    clr: f64,
    fixed: bool,
    edge_idx: usize,
}

#[derive(Clone, Copy)]
struct Via {
    x: i32,
    y: i32,
    net_id: u32,
    dia: f64,
    drill: f64,
    clr: f64,
    top_l: usize,
    bot_l: usize,
    fixed: bool,
    edge_idx: usize,
}

#[derive(Clone, Copy, Eq, PartialEq)]
struct HeapItem {
    f: i32,
    g: i32,
    node: usize,
}

impl Ord for HeapItem {
    fn cmp(&self, other: &Self) -> Ordering {
        other.f.cmp(&self.f).then_with(|| other.g.cmp(&self.g))
    }
}
impl PartialOrd for HeapItem {
    fn partial_cmp(&self, other: &Self) -> Option<Ordering> {
        Some(self.cmp(other))
    }
}

#[inline]
fn idx(l: usize, x: i32, y: i32) -> usize {
    l * NXY + (y as usize) * NX + (x as usize)
}

#[inline]
fn xy_idx(x: i32, y: i32) -> usize {
    (y as usize) * NX + (x as usize)
}

fn dist_pt_box(px: f64, py: f64, x1: f64, y1: f64, x2: f64, y2: f64) -> f64 {
    let dx = if px < x1 { x1 - px } else if px > x2 { px - x2 } else { 0.0 };
    let dy = if py < y1 { y1 - py } else if py > y2 { py - y2 } else { 0.0 };
    (dx * dx + dy * dy).sqrt()
}

fn dist_pt_seg(px: f64, py: f64, ax: f64, ay: f64, bx: f64, by: f64) -> f64 {
    let vx = bx - ax;
    let vy = by - ay;
    let l2 = vx * vx + vy * vy;
    if l2 < 1e-12 {
        return ((px - ax).powi(2) + (py - ay).powi(2)).sqrt();
    }
    let t = (((px - ax) * vx + (py - ay) * vy) / l2).clamp(0.0, 1.0);
    let qx = ax + t * vx;
    let qy = ay + t * vy;
    ((px - qx).powi(2) + (py - qy).powi(2)).sqrt()
}

fn segs_intersect(ax: f64, ay: f64, bx: f64, by: f64, cx: f64, cy: f64, dx: f64, dy: f64) -> bool {
    let ccw = |p1x: f64, p1y: f64, p2x: f64, p2y: f64, p3x: f64, p3y: f64| -> f64 {
        (p2x - p1x) * (p3y - p1y) - (p2y - p1y) * (p3x - p1x)
    };
    let d1 = ccw(cx, cy, dx, dy, ax, ay);
    let d2 = ccw(cx, cy, dx, dy, bx, by);
    let d3 = ccw(ax, ay, bx, by, cx, cy);
    let d4 = ccw(ax, ay, bx, by, dx, dy);
    ((d1 > 0.0 && d2 < 0.0) || (d1 < 0.0 && d2 > 0.0))
        && ((d3 > 0.0 && d4 < 0.0) || (d3 < 0.0 && d4 > 0.0))
}

fn dist_seg_seg(ax: f64, ay: f64, bx: f64, by: f64, cx: f64, cy: f64, dx: f64, dy: f64) -> f64 {
    if segs_intersect(ax, ay, bx, by, cx, cy, dx, dy) {
        return 0.0;
    }
    dist_pt_seg(ax, ay, cx, cy, dx, dy)
        .min(dist_pt_seg(bx, by, cx, cy, dx, dy))
        .min(dist_pt_seg(cx, cy, ax, ay, bx, by))
        .min(dist_pt_seg(dx, dy, ax, ay, bx, by))
}

#[derive(Clone)]
struct Grid {
    board_ok: Vec<u8>,
    rf_keepout: Vec<bool>,
    fp_keepout_mask: Vec<u8>,
    pads: Vec<Pad>,
    pad_buckets: Vec<Vec<usize>>,
    pad_ok_any: Vec<bool>,
    via_pad_ok_any: Vec<bool>,
    segs: Vec<Option<Seg>>,
    seg_buckets: Vec<Vec<usize>>,
    seg_near: Vec<u16>,
    occ_soft: Vec<u16>,
    soft_cnt: Vec<u16>,
    soft_rf_cnt: Vec<u16>,
    soft_net_xor: Vec<u32>,
    occ_fixed: Vec<u16>,
    coarse_occ: Vec<u16>,
    vias: Vec<Option<Via>>,
    via_buckets: Vec<Vec<usize>>,
    via_near: Vec<u16>,
    via_occ_soft: Vec<u16>,
    via_soft_cnt: Vec<u16>,
    via_occ_fixed: Vec<u16>,
    port_halo: Vec<u16>,
    rf_nets: std::collections::HashSet<u32>,
    hist: Vec<u16>,
    via_hist: Vec<u16>,
}

impl Grid {
    fn new(board_ok: Vec<u8>, rf_keepout: Vec<bool>, fp_keepout_mask: Vec<u8>, pads: Vec<Pad>) -> Self {
        let mut pad_buckets = vec![Vec::new(); 108 * 108];
        let mut pad_ok_any = vec![true; NL * NXY];
        let mut via_pad_ok_any = vec![true; NXY];
        for (pi, p) in pads.iter().enumerate() {
            let bx1 = (((p.x1 - 0.65) * 2.0).floor().max(0.0) as usize).min(107);
            let bx2 = (((p.x2 + 0.65) * 2.0).floor().max(0.0) as usize).min(107);
            let by1 = (((p.y1 - 0.65) * 2.0).floor().max(0.0) as usize).min(107);
            let by2 = (((p.y2 + 0.65) * 2.0).floor().max(0.0) as usize).min(107);
            for by in by1..=by2 {
                for bx in bx1..=bx2 {
                    pad_buckets[by * 108 + bx].push(pi);
                }
            }
            let gx1 = ((p.x1 - 0.52).floor().max(0.0) * SCALE) as i32;
            let gx2 = ((p.x2 + 0.52).ceil() * SCALE) as i32;
            let gy1 = ((p.y1 - 0.52).floor().max(0.0) * SCALE) as i32;
            let gy2 = ((p.y2 + 0.52).ceil() * SCALE) as i32;
            let x1i = gx1.clamp(0, NX as i32 - 1);
            let x2i = gx2.clamp(0, NX as i32 - 1);
            let y1i = gy1.clamp(0, NY as i32 - 1);
            let y2i = gy2.clamp(0, NY as i32 - 1);
            for gy in y1i..=y2i {
                for gx in x1i..=x2i {
                    via_pad_ok_any[xy_idx(gx, gy)] = false;
                }
            }
            for l in 0..NL {
                if (p.layer_mask & (1u8 << l)) != 0 {
                    for gy in y1i..=y2i {
                        for gx in x1i..=x2i {
                            pad_ok_any[idx(l, gx, gy)] = false;
                        }
                    }
                }
            }
        }
        Self {
            board_ok,
            rf_keepout,
            fp_keepout_mask,
            pads,
            pad_buckets,
            pad_ok_any,
            via_pad_ok_any,
            segs: Vec::new(),
            seg_buckets: vec![Vec::new(); NL * 108 * 108],
            seg_near: vec![0; NL * NXY],
            occ_soft: vec![0; NL * NXY],
            soft_cnt: vec![0; NL * NXY],
            soft_rf_cnt: vec![0; NL * NXY],
            soft_net_xor: vec![0; NL * NXY],
            occ_fixed: vec![0; NL * NXY],
            coarse_occ: vec![0; 108 * 108],
            vias: Vec::new(),
            via_buckets: vec![Vec::new(); 108 * 108],
            via_near: vec![0; NXY],
            via_occ_soft: vec![0; NXY],
            via_soft_cnt: vec![0; NXY],
            via_occ_fixed: vec![0; NXY],
            port_halo: vec![0; NL * NXY],
            rf_nets: std::collections::HashSet::new(),
            hist: vec![0; NL * NXY],
            via_hist: vec![0; NXY],
        }
    }

    #[inline]
    fn layer_bit(l: usize) -> u8 {
        1u8 << l
    }

    #[inline]
    fn cell_clear_of_pads(&self, l: usize, gx: i32, gy: i32, net_id: u32, half_w: f64, clr: f64) -> bool {
        if half_w <= 0.150 && clr <= 0.200 && self.pad_ok_any[idx(l, gx, gy)] {
            return true;
        }
        self.point_clear_of_pads(l, gx as f64 / SCALE, gy as f64 / SCALE, net_id, half_w, clr)
    }

    fn point_clear_of_pads(&self, l: usize, x: f64, y: f64, net_id: u32, half_w: f64, clr: f64) -> bool {
        let bx = (((x) * 2.0).floor().max(0.0) as usize).min(107);
        let by = (((y) * 2.0).floor().max(0.0) as usize).min(107);
        let lbit = Self::layer_bit(l);
        for &pi in &self.pad_buckets[by * 108 + bx] {
            let p = &self.pads[pi];
            if p.net_id == net_id {
                continue;
            }
            if (p.layer_mask & lbit) == 0 {
                continue;
            }
            // NPTH mechanical holes (net_id==0 && layer_mask==0x1F) require >= 0.30mm JLCPCB drill-to-copper clearance
            let req = if p.net_id == 0 && p.layer_mask == 0x1F {
                half_w + NPTH_TO_CU
            } else {
                half_w + clr.max(p.clr)
            };
            let pw = p.x2 - p.x1;
            let ph = p.y2 - p.y1;
            let d = if pw <= 0.32 && ph <= 0.32 && (pw - ph).abs() < 0.02 {
                let pcx = (p.x1 + p.x2) * 0.5;
                let pcy = (p.y1 + p.y2) * 0.5;
                ((x - pcx).powi(2) + (y - pcy).powi(2)).sqrt() - pw * 0.5
            } else {
                dist_pt_box(x, y, p.x1, p.y1, p.x2, p.y2)
            };
            if d < req + if clr >= 0.155 { -0.002 } else { 0.002 } {
                return false;
            }
        }
        true
    }

    #[inline]
    fn via_clear_of_pads(&self, gx: i32, gy: i32, net_id: u32, via_r: f64, drill_r: f64, clr: f64) -> bool {
        if via_r <= VIA_R + 0.005 && drill_r <= DRILL_R + 0.005 && clr <= 0.200 && self.via_pad_ok_any[xy_idx(gx, gy)] {
            return true;
        }
        let x = gx as f64 / SCALE;
        let y = gy as f64 / SCALE;
        let bx = (((x) * 2.0).floor().max(0.0) as usize).min(107);
        let by = (((y) * 2.0).floor().max(0.0) as usize).min(107);
        for &pi in &self.pad_buckets[by * 108 + bx] {
            let p = &self.pads[pi];
            if p.net_id == net_id {
                // P0-09: strictly forbid non-EPAD via-in-pad & off-center pad-edge-breaking vias on all SMD pads!
                if p.layer_mask != 0x1F && dist_pt_box(x, y, p.x1, p.y1, p.x2, p.y2) < via_r + 0.015 {
                    return false;
                }
                continue;
            }
            let req = if p.net_id == 0 && p.layer_mask == 0x1F {
                via_r + NPTH_TO_CU
            } else if p.layer_mask == 0x1F {
                via_r + HOLE_TO_CU.max(clr.max(p.clr))
            } else {
                (via_r + clr.max(p.clr)).max(drill_r + 0.2550)
            } + 0.001;
            let pw = p.x2 - p.x1;
            let ph = p.y2 - p.y1;
            let d = if pw <= 0.32 && ph <= 0.32 && (pw - ph).abs() < 0.02 {
                let pcx = (p.x1 + p.x2) * 0.5;
                let pcy = (p.y1 + p.y2) * 0.5;
                ((x - pcx).powi(2) + (y - pcy).powi(2)).sqrt() - pw * 0.5
            } else {
                dist_pt_box(x, y, p.x1, p.y1, p.x2, p.y2)
            };
            if d < req {
                return false;
            }
        }
        true
    }

    #[inline]
    fn step_status_fast(&self, l: usize, ax_g: i32, ay_g: i32, bx_g: i32, by_g: i32, net_id: u32, hw: f64, clr: f64) -> u8 {
        let ni_a = idx(l, ax_g, ay_g);
        let ni_b = idx(l, bx_g, by_g);
        let xyi_a = xy_idx(ax_g, ay_g);
        let xyi_b = xy_idx(bx_g, by_g);
        let xyi_m = xy_idx((ax_g + bx_g) / 2, (ay_g + by_g) / 2);
        let one_step = (bx_g - ax_g).abs() <= 1 && (by_g - ay_g).abs() <= 1;
        if one_step
            && self.occ_fixed[ni_a] == 0 && self.occ_fixed[ni_b] == 0
            && self.via_occ_fixed[xyi_a] == 0 && self.via_occ_fixed[xyi_b] == 0
            && self.via_occ_fixed[xyi_m] == 0
        {
            if self.occ_soft[ni_a] == 0 && self.occ_soft[ni_b] == 0
                && self.via_occ_soft[xyi_a] == 0 && self.via_occ_soft[xyi_b] == 0
                && self.via_occ_soft[xyi_m] == 0
                && hw <= 0.056 && clr <= 0.101
            {
                return 0;
            }
            if hw <= 0.047 && clr <= 0.092 && self.soft_rf_cnt[ni_a] == 0 && self.soft_rf_cnt[ni_b] == 0
                && self.via_occ_soft[xyi_a] == 0 && self.via_occ_soft[xyi_b] == 0
            {
                let cb = self.soft_cnt[ni_b];
                if cb >= 2 { return 10 + (cb.min(12) as u8); }
                if cb == 1 && self.soft_net_xor[ni_b] != net_id { return 11; }
            }
        }
        self.step_status(l, ax_g, ay_g, bx_g, by_g, net_id, hw, clr)
    }

    // Fast zero-allocation status: 0=clear, 2=fixed_blocked, 3=rf_conflict, 11..=25=(10 + soft_conflict_count)
    fn step_status(&self, l: usize, ax_g: i32, ay_g: i32, bx_g: i32, by_g: i32, net_id: u32, hw: f64, clr: f64) -> u8 {
        let ni = idx(l, bx_g, by_g);
        let xyi = xy_idx(bx_g, by_g);
        if self.seg_near[ni] == 0 && self.via_near[xyi] == 0 {
            return 0;
        }

        let ax = ax_g as f64 / SCALE;
        let ay = ay_g as f64 / SCALE;
        let bx = bx_g as f64 / SCALE;
        let by = by_g as f64 / SCALE;
        let mx = (ax + bx) * 0.5;
        let my = (ay + by) * 0.5;
        let bxi = (((mx) * 2.0).floor().max(0.0) as usize).min(107);
        let byi = (((my) * 2.0).floor().max(0.0) as usize).min(107);
        let mut soft: u8 = 0; let mut crit = false;
        let mut last_e = usize::MAX;
        for &si in &self.seg_buckets[l * 108 * 108 + byi * 108 + bxi] {
            if let Some(s) = &self.segs[si] {
                if s.net_id == net_id { continue; }
                let req = hw + s.width * 0.5 + clr.max(s.clr) + 0.004;
                let d = dist_seg_seg(ax, ay, bx, by, s.x1 as f64 / SCALE, s.y1 as f64 / SCALE, s.x2 as f64 / SCALE, s.y2 as f64 / SCALE);
                if d < req {
                    if s.fixed { return 2; }
                    if self.rf_nets.contains(&s.net_id) { crit = true; }
                    if s.edge_idx != last_e { last_e = s.edge_idx; soft = soft.saturating_add(1).min(14); }
                }
            }
        }
        for &vi in &self.via_buckets[byi * 108 + bxi] {
            if let Some(v) = &self.vias[vi] {
                if v.net_id == net_id || l < v.top_l || l > v.bot_l { continue; }
                let fix_m = 0.0005;
                let req = (v.dia * 0.5 + hw + clr.max(v.clr)).max(v.drill * 0.5 + hw + HOLE_TO_CU) + fix_m;
                let d = dist_pt_seg(v.x as f64 / SCALE, v.y as f64 / SCALE, ax, ay, bx, by);
                if d < req {
                    if v.fixed { return 2; }
                    if self.rf_nets.contains(&v.net_id) { crit = true; }
                    soft = soft.saturating_add(2).min(14);
                }
            }
        }
        if crit { 3 } else if soft > 0 { 10 + soft } else { 0 }
    }

    #[inline]
    fn via_status_fast(&self, gx: i32, gy: i32, net_id: u32, dia: f64, drill: f64, clr: f64) -> u8 {
        let xyi = xy_idx(gx, gy);
        if self.via_near[xyi] == 0
            && self.seg_near[idx(0, gx, gy)] == 0
            && self.seg_near[idx(1, gx, gy)] == 0
            && self.seg_near[idx(2, gx, gy)] == 0
            && self.seg_near[idx(3, gx, gy)] == 0
            && self.seg_near[idx(4, gx, gy)] == 0
            && self.seg_near[idx(5, gx, gy)] == 0
        {
            return 0;
        }
        // occ_fixed covers full near_r (>=s.w/2+0.42mm > 0.367mm), via_occ_fixed covers 0.56mm (>0.542mm),
        // and soft_rf_cnt covers full near_r — so this O(1) path has ZERO false-soft returns on fixed/RF!
        if clr <= 0.116
            && self.via_occ_fixed[xyi] == 0
            && self.occ_fixed[idx(0, gx, gy)] == 0
            && self.occ_fixed[idx(1, gx, gy)] == 0
            && self.occ_fixed[idx(2, gx, gy)] == 0
            && self.occ_fixed[idx(3, gx, gy)] == 0
            && self.occ_fixed[idx(4, gx, gy)] == 0
            && self.occ_fixed[idx(5, gx, gy)] == 0
            && self.soft_rf_cnt[idx(0, gx, gy)] == 0
            && self.soft_rf_cnt[idx(4, gx, gy)] == 0
        {
            let mut tot: u8 = (self.via_soft_cnt[xyi].min(7) as u8).saturating_mul(2).min(15);
            for vl in 0..NL {
                let ni = idx(vl, gx, gy);
                let c = self.soft_cnt[ni];
                if c >= 2 { tot = tot.saturating_add(c.min(15) as u8).min(15); }
                else if c == 1 && self.soft_net_xor[ni] != net_id { tot = tot.saturating_add(1).min(15); }
            }
            if tot > 0 { return 10 + tot; }
        }
        self.via_status(gx, gy, net_id, dia, drill, clr)
    }

    fn via_status(&self, gx: i32, gy: i32, net_id: u32, dia: f64, drill: f64, clr: f64) -> u8 {
        if self.via_near[xy_idx(gx, gy)] == 0
            && (0..NL).all(|l| self.seg_near[idx(l, gx, gy)] == 0)
        {
            return 0;
        }
        let vx = gx as f64 / SCALE;
        let vy = gy as f64 / SCALE;
        let bxi = (((vx) * 2.0).floor().max(0.0) as usize).min(107);
        let byi = (((vy) * 2.0).floor().max(0.0) as usize).min(107);
        let vr = dia * 0.5;
        let dr = drill * 0.5;
        let mut soft: u8 = 0; let mut crit = false;
        for l in 0..NL {
            if self.seg_near[idx(l, gx, gy)] == 0 { continue; }
            let mut last_e = usize::MAX;
            for &si in &self.seg_buckets[l * 108 * 108 + byi * 108 + bxi] {
                if let Some(s) = &self.segs[si] {
                    if s.net_id == net_id { continue; }
                    let req = (vr + s.width * 0.5 + clr.max(s.clr)).max(dr + s.width * 0.5 + HOLE_TO_CU) + 0.0005;
                    let d = dist_pt_seg(vx, vy, s.x1 as f64 / SCALE, s.y1 as f64 / SCALE, s.x2 as f64 / SCALE, s.y2 as f64 / SCALE);
                    if d < req {
                        if s.fixed { return 2; }
                        if self.rf_nets.contains(&s.net_id) { crit = true; }
                        if s.edge_idx != last_e { last_e = s.edge_idx; soft = soft.saturating_add(1).min(15); }
                    }
                }
            }
        }
        for &vi in &self.via_buckets[byi * 108 + bxi] {
            if let Some(v) = &self.vias[vi] {
                let d = ((vx - v.x as f64 / SCALE).powi(2) + (vy - v.y as f64 / SCALE).powi(2)).sqrt();
                if v.net_id == net_id {
                    if d > 0.01 && d < (dr + v.drill * 0.5 + 0.26) {
                        if v.fixed { return 2; }
                        if self.rf_nets.contains(&v.net_id) { crit = true; }
                        soft = soft.saturating_add(2).min(15);
                    }
                    continue;
                }
                let req = (vr + v.dia * 0.5 + clr.max(v.clr))
                    .max(dr + v.drill * 0.5 + HOLE_TO_HOLE)
                    .max(dr + v.dia * 0.5 + HOLE_TO_CU)
                    .max(vr + v.drill * 0.5 + HOLE_TO_CU)
                    + 0.001;
                if d < req {
                    if v.fixed { return 2; }
                    if self.rf_nets.contains(&v.net_id) { crit = true; }
                    soft = soft.saturating_add(2).min(15);
                }
            }
        }
        if crit { 3 } else if soft > 0 { 10 + soft } else { 0 }
    }

    fn has_same_net_via(&self, gx: i32, gy: i32, net_id: u32) -> bool {
        let vx = gx as f64 / SCALE;
        let vy = gy as f64 / SCALE;
        let bxi = (((vx) * 2.0).floor().max(0.0) as usize).min(107);
        let byi = (((vy) * 2.0).floor().max(0.0) as usize).min(107);
        for &vi in &self.via_buckets[byi * 108 + bxi] {
            if let Some(v) = &self.vias[vi] {
                if v.net_id == net_id && v.x == gx && v.y == gy {
                    return true;
                }
            }
        }
        false
    }

    fn has_same_net_anchor_on_layer(&self, l: usize, gx: i32, gy: i32, net_id: u32) -> bool {
        let vx = gx as f64 / SCALE;
        let vy = gy as f64 / SCALE;
        let bxi = (((vx) * 2.0).floor().max(0.0) as usize).min(107);
        let byi = (((vy) * 2.0).floor().max(0.0) as usize).min(107);
        // Any already-connected same-net track endpoint on this layer (0-via daisy chain!)
        for &si in &self.seg_buckets[l * 108 * 108 + byi * 108 + bxi] {
            if let Some(s) = &self.segs[si] {
                if s.net_id == net_id && !s.fixed && ((s.x1 == gx && s.y1 == gy) || (s.x2 == gx && s.y2 == gy)) {
                    return true;
                }
            }
        }
        // Any same-net THT pad or thermal EPAD (containing a same-net via) on this layer!
        for &vi in &self.via_buckets[byi * 108 + bxi] {
            if let Some(v) = &self.vias[vi] {
                if v.net_id == net_id && (v.x - gx).abs() <= 1 && (v.y - gy).abs() <= 1 {
                    let dx = vx - v.x as f64 / SCALE;
                    let dy = vy - v.y as f64 / SCALE;
                    if dx * dx + dy * dy <= 0.14 * 0.14 {
                        return true;
                    }
                }
            }
        }
        false
    }

    fn has_fixed_same_net_via(&self, gx: i32, gy: i32, net_id: u32) -> bool {
        let vx = gx as f64 / SCALE;
        let vy = gy as f64 / SCALE;
        let bxi = (((vx) * 2.0).floor().max(0.0) as usize).min(107);
        let byi = (((vy) * 2.0).floor().max(0.0) as usize).min(107);
        for &vi in &self.via_buckets[byi * 108 + bxi] {
            if let Some(v) = &self.vias[vi] {
                if v.fixed && v.net_id == net_id && v.x == gx && v.y == gy {
                    return true;
                }
            }
        }
        false
    }

    fn has_step_conflict(&self, l: usize, ax_g: i32, ay_g: i32, bx_g: i32, by_g: i32, net_id: u32, hw: f64, clr: f64) -> bool {
        let ni = idx(l, bx_g, by_g);
        let xyi = xy_idx(bx_g, by_g);
        if self.seg_near[ni] == 0 && self.via_near[xyi] == 0 {
            return false;
        }
        let ni_a = idx(l, ax_g, ay_g);
        let xyi_a = xy_idx(ax_g, ay_g);
        let xyi_m = xy_idx((ax_g + bx_g) / 2, (ay_g + by_g) / 2);
        if (bx_g - ax_g).abs() <= 1 && (by_g - ay_g).abs() <= 1
            && hw <= 0.055 && clr <= 0.101
            && self.occ_fixed[ni] == 0 && self.occ_soft[ni] == 0
            && self.occ_fixed[ni_a] == 0 && self.occ_soft[ni_a] == 0
            && self.via_occ_fixed[xyi] == 0 && self.via_occ_soft[xyi] == 0
            && self.via_occ_fixed[xyi_a] == 0 && self.via_occ_soft[xyi_a] == 0
            && self.via_occ_fixed[xyi_m] == 0 && self.via_occ_soft[xyi_m] == 0
        {
            return false;
        }
        let ax = ax_g as f64 / SCALE;
        let ay = ay_g as f64 / SCALE;
        let bx = bx_g as f64 / SCALE;
        let by = by_g as f64 / SCALE;
        let mx = (ax + bx) * 0.5;
        let my = (ay + by) * 0.5;
        let bxi = (((mx) * 2.0).floor().max(0.0) as usize).min(107);
        let byi = (((my) * 2.0).floor().max(0.0) as usize).min(107);
        for &si in &self.seg_buckets[l * 108 * 108 + byi * 108 + bxi] {
            if let Some(s) = &self.segs[si] {
                if s.net_id == net_id { continue; }
                let pad_q = 0.004;
                let req = hw + s.width * 0.5 + clr.max(s.clr) + pad_q;
                let d = dist_seg_seg(
                    ax, ay, bx, by,
                    s.x1 as f64 / SCALE, s.y1 as f64 / SCALE,
                    s.x2 as f64 / SCALE, s.y2 as f64 / SCALE,
                );
                if d < req { return true; }
            }
        }
        for &vi in &self.via_buckets[byi * 108 + bxi] {
            if let Some(v) = &self.vias[vi] {
                if v.net_id == net_id || l < v.top_l || l > v.bot_l { continue; }
                let fix_m = 0.0005;
                let req = (v.dia * 0.5 + hw + clr.max(v.clr)).max(v.drill * 0.5 + hw + HOLE_TO_CU) + fix_m;
                let d = dist_pt_seg(v.x as f64 / SCALE, v.y as f64 / SCALE, ax, ay, bx, by);
                if d < req { return true; }
            }
        }
        false
    }

    fn has_via_conflict(&self, gx: i32, gy: i32, net_id: u32, dia: f64, drill: f64, clr: f64) -> bool {
        if self.via_near[xy_idx(gx, gy)] == 0
            && (0..NL).all(|l| self.seg_near[idx(l, gx, gy)] == 0)
        {
            return false;
        }
        let vx = gx as f64 / SCALE;
        let vy = gy as f64 / SCALE;
        let bxi = (((vx) * 2.0).floor().max(0.0) as usize).min(107);
        let byi = (((vy) * 2.0).floor().max(0.0) as usize).min(107);
        let vr = dia * 0.5;
        let dr = drill * 0.5;
        for l in 0..NL {
            if self.seg_near[idx(l, gx, gy)] == 0 { continue; }
            for &si in &self.seg_buckets[l * 108 * 108 + byi * 108 + bxi] {
                if let Some(s) = &self.segs[si] {
                    if s.net_id == net_id { continue; }
                    let pad_q = 0.0005;
                    let req = (vr + s.width * 0.5 + clr.max(s.clr)).max(dr + s.width * 0.5 + HOLE_TO_CU) + pad_q;
                    let d = dist_pt_seg(
                        vx, vy,
                        s.x1 as f64 / SCALE, s.y1 as f64 / SCALE,
                        s.x2 as f64 / SCALE, s.y2 as f64 / SCALE,
                    );
                    if d < req { return true; }
                }
            }
        }
        for &vi in &self.via_buckets[byi * 108 + bxi] {
            if let Some(v) = &self.vias[vi] {
                let d = ((vx - v.x as f64 / SCALE).powi(2) + (vy - v.y as f64 / SCALE).powi(2)).sqrt();
                if v.net_id == net_id {
                    if d > 0.01 && d < (dr + v.drill * 0.5 + 0.26) { return true; }
                    continue;
                }
                let req = (vr + v.dia * 0.5 + clr.max(v.clr))
                    .max(dr + v.drill * 0.5 + HOLE_TO_HOLE)
                    .max(dr + v.dia * 0.5 + HOLE_TO_CU)
                    .max(vr + v.drill * 0.5 + HOLE_TO_CU)
                    + 0.001;
                if d < req { return true; }
            }
        }
        false
    }

    fn via_step_clear(&self, gx: i32, gy: i32, net_id: u32, dia: f64, drill: f64, clr: f64) -> Vec<usize> {
        let vx = gx as f64 / SCALE;
        let vy = gy as f64 / SCALE;
        let bxi = (((vx) * 2.0).floor().max(0.0) as usize).min(107);
        let byi = (((vy) * 2.0).floor().max(0.0) as usize).min(107);
        let vr = dia * 0.5;
        let dr = drill * 0.5;
        let mut conflicts = Vec::new();
        for l in 0..NL {
            if self.seg_near[idx(l, gx, gy)] == 0 { continue; }
            for &si in &self.seg_buckets[l * 108 * 108 + byi * 108 + bxi] {
                if let Some(s) = &self.segs[si] {
                    if s.net_id == net_id { continue; }
                    let pad_q = 0.0005;
                    let req = (vr + s.width * 0.5 + clr.max(s.clr)).max(dr + s.width * 0.5 + HOLE_TO_CU) + pad_q;
                    let d = dist_pt_seg(
                        vx, vy,
                        s.x1 as f64 / SCALE, s.y1 as f64 / SCALE,
                        s.x2 as f64 / SCALE, s.y2 as f64 / SCALE,
                    );
                    let cid = if s.fixed { usize::MAX } else { s.edge_idx };
                    if d < req && !conflicts.contains(&cid) {
                        conflicts.push(cid);
                    }
                }
            }
        }
        for &vi in &self.via_buckets[byi * 108 + bxi] {
            if let Some(v) = &self.vias[vi] {
                let d = ((vx - v.x as f64 / SCALE).powi(2) + (vy - v.y as f64 / SCALE).powi(2)).sqrt();
                if v.net_id == net_id {
                    if d > 0.01 && d < (dr + v.drill * 0.5 + 0.26) {
                        let cid = if v.fixed { usize::MAX } else { v.edge_idx };
                        if !conflicts.contains(&cid) {
                            conflicts.push(cid);
                        }
                    }
                    continue;
                }
                let req = (vr + v.dia * 0.5 + clr.max(v.clr))
                    .max(dr + v.drill * 0.5 + HOLE_TO_HOLE)
                    .max(dr + v.dia * 0.5 + HOLE_TO_CU)
                    .max(vr + v.drill * 0.5 + HOLE_TO_CU)
                    + 0.001;
                let cid = if v.fixed { usize::MAX } else { v.edge_idx };
                if d < req && !conflicts.contains(&cid) {
                    conflicts.push(cid);
                }
            }
        }
        conflicts
    }

    fn seg_all_conflicts(&self, s: &Seg) -> Vec<usize> {
        let ax = s.x1 as f64 / SCALE;
        let ay = s.y1 as f64 / SCALE;
        let bx = s.x2 as f64 / SCALE;
        let by = s.y2 as f64 / SCALE;
        let x1m = ax.min(bx) - 0.65;
        let x2m = ax.max(bx) + 0.65;
        let y1m = ay.min(by) - 0.65;
        let y2m = ay.max(by) + 0.65;
        let hw = s.width * 0.5;
        let mut conflicts = Vec::new();
        for byi in ((y1m * 2.0).floor().max(0.0) as usize).min(107)..=((y2m * 2.0).floor().max(0.0) as usize).min(107) {
            for bxi in ((x1m * 2.0).floor().max(0.0) as usize).min(107)..=((x2m * 2.0).floor().max(0.0) as usize).min(107) {
                for &si in &self.seg_buckets[s.layer * 108 * 108 + byi * 108 + bxi] {
                    if let Some(os) = &self.segs[si] {
                        if os.net_id == s.net_id { continue; }
                        let req = hw + os.width * 0.5 + s.clr.max(os.clr) + 0.004;
                        let d = dist_seg_seg(
                            ax, ay, bx, by,
                            os.x1 as f64 / SCALE, os.y1 as f64 / SCALE,
                            os.x2 as f64 / SCALE, os.y2 as f64 / SCALE,
                        );
                        let cid = if os.fixed { usize::MAX } else { os.edge_idx };
                        if d < req && !conflicts.contains(&cid) {
                            conflicts.push(cid);
                        }
                    }
                }
                for &vi in &self.via_buckets[byi * 108 + bxi] {
                    if let Some(v) = &self.vias[vi] {
                        if v.net_id == s.net_id || s.layer < v.top_l || s.layer > v.bot_l { continue; }
                        let req = (v.dia * 0.5 + hw + s.clr.max(v.clr)).max(v.drill * 0.5 + hw + HOLE_TO_CU) + 0.0005;
                        let d = dist_pt_seg(v.x as f64 / SCALE, v.y as f64 / SCALE, ax, ay, bx, by);
                        let cid = if v.fixed { usize::MAX } else { v.edge_idx };
                        if d < req && !conflicts.contains(&cid) {
                            conflicts.push(cid);
                        }
                    }
                }
            }
        }
        conflicts
    }

    fn add_seg(&mut self, s: Seg) -> usize {
        let si = self.segs.len();
        let x1m = s.x1.min(s.x2) as f64 / SCALE - 0.65;
        let x2m = s.x1.max(s.x2) as f64 / SCALE + 0.65;
        let y1m = s.y1.min(s.y2) as f64 / SCALE - 0.65;
        let y2m = s.y1.max(s.y2) as f64 / SCALE + 0.65;
        for by in ((y1m * 2.0).floor().max(0.0) as usize).min(107)..=((y2m * 2.0).floor().max(0.0) as usize).min(107) {
            for bx in ((x1m * 2.0).floor().max(0.0) as usize).min(107)..=((x2m * 2.0).floor().max(0.0) as usize).min(107) {
                self.seg_buckets[s.layer * 108 * 108 + by * 108 + bx].push(si);
            }
        }
        let gx1_b = s.x1.min(s.x2);
        let gx2_b = s.x1.max(s.x2);
        let gy1 = (s.y1.min(s.y2) - 10).clamp(0, NY as i32 - 1);
        let gy2 = (s.y1.max(s.y2) + 10).clamp(0, NY as i32 - 1);
        let dy_seg = s.y2 - s.y1;
        for gy in gy1..=gy2 {
            let (lx1, lx2) = if dy_seg == 0 {
                (gx1_b - 10, gx2_b + 10)
            } else {
                let cy_a = (gy - 10).clamp(s.y1.min(s.y2), s.y1.max(s.y2));
                let cy_b = (gy + 10).clamp(s.y1.min(s.y2), s.y1.max(s.y2));
                let cx_a = s.x1 + ((s.x2 - s.x1) as i64 * (cy_a - s.y1) as i64 / dy_seg as i64) as i32;
                let cx_b = s.x1 + ((s.x2 - s.x1) as i64 * (cy_b - s.y1) as i64 / dy_seg as i64) as i32;
                (cx_a.min(cx_b) - 10, cx_a.max(cx_b) + 10)
            };
            let base = s.layer * NXY + (gy as usize) * NX;
            let occ_r = s.width * 0.5 + 0.055 + s.clr.max(0.099) + 0.048;
            let exact_r = s.width * 0.5 + 0.0465 + s.clr.max(0.091) + 0.004;
            let near_r = (s.width * 0.5 + DRILL_R + HOLE_TO_CU).max(s.width * 0.5 + 0.085 + s.clr.max(0.115)) + 0.055;
            let gyf = gy as f64 / SCALE;
            let axf = s.x1 as f64 / SCALE; let ayf = s.y1 as f64 / SCALE;
            let bxf = s.x2 as f64 / SCALE; let byf = s.y2 as f64 / SCALE;
            for gx in lx1.clamp(0, NX as i32 - 1)..=lx2.clamp(0, NX as i32 - 1) {
                let d = dist_pt_seg(gx as f64 / SCALE, gyf, axf, ayf, bxf, byf);
                if d >= near_r { continue; }
                let ni = base + gx as usize;
                self.seg_near[ni] += 1;
                if s.fixed {
                    self.occ_fixed[ni] += 1;
                } else {
                    if self.rf_nets.contains(&s.net_id) { self.soft_rf_cnt[ni] += 1; }
                    if d < occ_r {
                        self.occ_soft[ni] += 1;
                        if d < exact_r { self.soft_cnt[ni] += 1; self.soft_net_xor[ni] ^= s.net_id; }
                        let ci = (((gy as f64 / SCALE * 2.0) as i32).clamp(0, 107) as usize) * 108 + (((gx as f64 / SCALE * 2.0) as i32).clamp(0, 107) as usize);
                        self.coarse_occ[ci] = self.coarse_occ[ci].saturating_add(1);
                    }
                }
            }
        }
        self.segs.push(Some(s));
        si
    }

    fn remove_seg(&mut self, si: usize) {
        if let Some(s) = self.segs[si].take() {
            let x1m = s.x1.min(s.x2) as f64 / SCALE - 0.65;
            let x2m = s.x1.max(s.x2) as f64 / SCALE + 0.65;
            let y1m = s.y1.min(s.y2) as f64 / SCALE - 0.65;
            let y2m = s.y1.max(s.y2) as f64 / SCALE + 0.65;
            for by in ((y1m * 2.0).floor().max(0.0) as usize).min(107)..=((y2m * 2.0).floor().max(0.0) as usize).min(107) {
                for bx in ((x1m * 2.0).floor().max(0.0) as usize).min(107)..=((x2m * 2.0).floor().max(0.0) as usize).min(107) {
                    self.seg_buckets[s.layer * 108 * 108 + by * 108 + bx].retain(|&id| id != si);
                }
            }
            let gx1_b = s.x1.min(s.x2);
            let gx2_b = s.x1.max(s.x2);
            let gy1 = (s.y1.min(s.y2) - 10).clamp(0, NY as i32 - 1);
            let gy2 = (s.y1.max(s.y2) + 10).clamp(0, NY as i32 - 1);
            let dy_seg = s.y2 - s.y1;
            for gy in gy1..=gy2 {
                let (lx1, lx2) = if dy_seg == 0 {
                    (gx1_b - 10, gx2_b + 10)
                } else {
                    let cy_a = (gy - 10).clamp(s.y1.min(s.y2), s.y1.max(s.y2));
                    let cy_b = (gy + 10).clamp(s.y1.min(s.y2), s.y1.max(s.y2));
                    let cx_a = s.x1 + ((s.x2 - s.x1) as i64 * (cy_a - s.y1) as i64 / dy_seg as i64) as i32;
                    let cx_b = s.x1 + ((s.x2 - s.x1) as i64 * (cy_b - s.y1) as i64 / dy_seg as i64) as i32;
                    (cx_a.min(cx_b) - 10, cx_a.max(cx_b) + 10)
                };
                let base = s.layer * NXY + (gy as usize) * NX;
                let occ_r = s.width * 0.5 + 0.055 + s.clr.max(0.099) + 0.048;
                let exact_r = s.width * 0.5 + 0.0465 + s.clr.max(0.091) + 0.004;
                let near_r = (s.width * 0.5 + DRILL_R + HOLE_TO_CU).max(s.width * 0.5 + 0.085 + s.clr.max(0.115)) + 0.055;
                let gyf = gy as f64 / SCALE;
                let axf = s.x1 as f64 / SCALE; let ayf = s.y1 as f64 / SCALE;
                let bxf = s.x2 as f64 / SCALE; let byf = s.y2 as f64 / SCALE;
                for gx in lx1.clamp(0, NX as i32 - 1)..=lx2.clamp(0, NX as i32 - 1) {
                    let d = dist_pt_seg(gx as f64 / SCALE, gyf, axf, ayf, bxf, byf);
                    if d >= near_r { continue; }
                    let ni = base + gx as usize;
                    self.seg_near[ni] -= 1;
                    if s.fixed {
                        self.occ_fixed[ni] -= 1;
                    } else {
                        if self.rf_nets.contains(&s.net_id) { self.soft_rf_cnt[ni] -= 1; }
                        if d < occ_r {
                            self.occ_soft[ni] -= 1;
                            if d < exact_r { self.soft_cnt[ni] -= 1; self.soft_net_xor[ni] ^= s.net_id; }
                            let ci = (((gy as f64 / SCALE * 2.0) as i32).clamp(0, 107) as usize) * 108 + (((gx as f64 / SCALE * 2.0) as i32).clamp(0, 107) as usize);
                            self.coarse_occ[ci] = self.coarse_occ[ci].saturating_sub(1);
                        }
                    }
                }
            }
        }
    }

    fn add_via(&mut self, v: Via) -> usize {
        let vi = self.vias.len();
        let xm = v.x as f64 / SCALE;
        let ym = v.y as f64 / SCALE;
        for by in (((ym - 0.78) * 2.0).floor().max(0.0) as usize).min(107)..=(((ym + 0.78) * 2.0).floor().max(0.0) as usize).min(107) {
            for bx in (((xm - 0.78) * 2.0).floor().max(0.0) as usize).min(107)..=(((xm + 0.78) * 2.0).floor().max(0.0) as usize).min(107) {
                self.via_buckets[by * 108 + bx].push(vi);
            }
        }
        let gx1 = (v.x - 12).clamp(0, NX as i32 - 1);
        let gx2 = (v.x + 12).clamp(0, NX as i32 - 1);
        let gy1 = (v.y - 12).clamp(0, NY as i32 - 1);
        let gy2 = (v.y + 12).clamp(0, NY as i32 - 1);
        let v_r = if v.fixed {
            (v.dia * 0.5 + DRILL_R + HOLE_TO_CU).max(v.drill * 0.5 + VIA_R + HOLE_TO_CU) + 0.025
        } else {
            (v.dia * 0.5 + 0.056 + v.clr.max(0.100)).max(v.drill * 0.5 + 0.056 + HOLE_TO_CU) + 0.052
        };
        let vxf = v.x as f64 / SCALE; let vyf = v.y as f64 / SCALE;
        for gy in gy1..=gy2 {
            let base = (gy as usize) * NX;
            let dyf = gy as f64 / SCALE - vyf;
            for gx in gx1..=gx2 {
                let xyi = base + gx as usize;
                self.via_near[xyi] += 1;
                let dxf = gx as f64 / SCALE - vxf;
                let dv = (dxf * dxf + dyf * dyf).sqrt();
                if dv < v_r {
                    if v.fixed { self.via_occ_fixed[xyi] += 1; } else {
                        self.via_occ_soft[xyi] += 1;
                        self.via_soft_cnt[xyi] += 1;
                    }
                }
            }
        }
        self.vias.push(Some(v));
        vi
    }

    fn remove_via(&mut self, vi: usize) {
        if let Some(v) = self.vias[vi].take() {
            let xm = v.x as f64 / SCALE;
            let ym = v.y as f64 / SCALE;
            for by in (((ym - 0.78) * 2.0).floor().max(0.0) as usize).min(107)..=(((ym + 0.78) * 2.0).floor().max(0.0) as usize).min(107) {
                for bx in (((xm - 0.78) * 2.0).floor().max(0.0) as usize).min(107)..=(((xm + 0.78) * 2.0).floor().max(0.0) as usize).min(107) {
                    self.via_buckets[by * 108 + bx].retain(|&id| id != vi);
                }
            }
            let gx1 = (v.x - 12).clamp(0, NX as i32 - 1);
            let gx2 = (v.x + 12).clamp(0, NX as i32 - 1);
            let gy1 = (v.y - 12).clamp(0, NY as i32 - 1);
            let gy2 = (v.y + 12).clamp(0, NY as i32 - 1);
            let v_r = if v.fixed {
            (v.dia * 0.5 + DRILL_R + HOLE_TO_CU).max(v.drill * 0.5 + VIA_R + HOLE_TO_CU) + 0.025
        } else {
            (v.dia * 0.5 + 0.056 + v.clr.max(0.100)).max(v.drill * 0.5 + 0.056 + HOLE_TO_CU) + 0.052
        };
            let vxf = v.x as f64 / SCALE; let vyf = v.y as f64 / SCALE;
            for gy in gy1..=gy2 {
                let base = (gy as usize) * NX;
                let dyf = gy as f64 / SCALE - vyf;
                for gx in gx1..=gx2 {
                    let xyi = base + gx as usize;
                    self.via_near[xyi] -= 1;
                    let dxf = gx as f64 / SCALE - vxf;
                    let dv = (dxf * dxf + dyf * dyf).sqrt();
                    if dv < v_r {
                        if v.fixed { self.via_occ_fixed[xyi] -= 1; } else {
                            self.via_occ_soft[xyi] -= 1;
                            self.via_soft_cnt[xyi] -= 1;
                        }
                    }
                }
            }
        }
    }
}

fn can_escape(grid: &Grid, net: &NetInfo, p: &Port, other: &Port, allow_congestion: bool, seen: &mut [u32], stamp: u32) -> bool {
    let mut q = std::collections::VecDeque::new();
    let start = idx(p.layer, p.gx, p.gy);
    let end = idx(other.layer, other.gx, other.gy);
    seen[start] = stamp;
    q.push_back(start);
    let dirs: [(i32, i32); 8] = [(1,0),(-1,0),(0,1),(0,-1),(1,1),(1,-1),(-1,1),(-1,-1)];
    let hw = net.width * 0.5;
    let clr = net.clearance;
    let mut cnt = 0usize;
    while let Some(node) = q.pop_front() {
        if node == end { return true; }
        cnt += 1;
        if cnt >= 1400 { return true; }
        let l = node / NXY;
        let rem = node % NXY;
        let x = (rem % NX) as i32;
        let y = (rem / NX) as i32;
        for &(dx, dy) in &dirs {
            let nx = x + dx; let ny = y + dy;
            if nx < 4 || nx >= (NX as i32 - 4) || ny < 4 || ny >= (NY as i32 - 4) { continue; }
            let xyi = xy_idx(nx, ny);
            let min_ok = if net.is_rf || net.is_power { 2 } else { 1 };
            if grid.board_ok[xyi] < min_ok { continue; }
            if grid.rf_keepout[xyi] && (!net.is_rf || (l != 0 && l != p.layer && l != other.layer)) { continue; }
            if (grid.fp_keepout_mask[xyi] & fpk_bit(l)) != 0 { continue; }
            let nnode = idx(l, nx, ny);
            if seen[nnode] == stamp { continue; }
            let exit_p = (nx - p.gx).abs().max((ny - p.gy).abs()) <= 4 || (nx - other.gx).abs().max((ny - other.gy).abs()) <= 4;
            let p_hw = if exit_p && !net.is_rf && !net.is_diff { hw.min(0.047) } else { hw };
            if nnode != end && !grid.cell_clear_of_pads(l, nx, ny, net.id, p_hw, clr) { continue; }
            if nnode != end && idx(l, x, y) != start && ((nx - x).abs() > 0 && (ny - y).abs() > 0 || (nx - x).abs() == 2 || (ny - y).abs() == 2) {
                if !grid.point_clear_of_pads(l, (x + nx) as f64 / (2.0 * SCALE), (y + ny) as f64 / (2.0 * SCALE), net.id, p_hw, clr) { continue; }
            }
            if allow_congestion {
                if grid.step_status(l, x, y, nx, ny, net.id, p_hw, clr) == 2 { continue; }
            } else if grid.has_step_conflict(l, x, y, nx, ny, net.id, p_hw, clr) { continue; }
            seen[nnode] = stamp;
            q.push_back(nnode);
        }
        let xyi = xy_idx(x, y);
        let reuse_via = grid.has_same_net_via(x, y, net.id);
        let rf_no_via = is_zero_via_net(net, p.layer, other.layer);
        if !rf_no_via && (reuse_via || (!grid.rf_keepout[xyi] && grid.board_ok[xyi] == 3 && (grid.fp_keepout_mask[xyi] & (1u8 << 5)) == 0 && grid.via_clear_of_pads(x, y, net.id, VIA_R, DRILL_R, clr))) {
            let v_ok = if reuse_via { true } else if allow_congestion { grid.via_status(x, y, net.id, VIA_DIA, VIA_DRILL, clr) != 2 } else { !grid.has_via_conflict(x, y, net.id, VIA_DIA, VIA_DRILL, clr) };
            if v_ok {
                for nl in 0..NL {
                    if nl == l || !layer_allowed(nl, net) { continue; }
                    if (grid.fp_keepout_mask[xyi] & fpk_bit(nl)) != 0 { continue; }
                    if !reuse_via && !grid.cell_clear_of_pads(nl, x, y, net.id, VIA_R, clr) { continue; }
                    let nnode = idx(nl, x, y);
                    if seen[nnode] != stamp { seen[nnode] = stamp; q.push_back(nnode); }
                }
            }
        }
    }
    false
}

fn build_h2d(grid: &Grid, is_rf: bool, min_ok: u8, dst_gx: i32, dst_gy: i32, _src_gx: i32, _src_gy: i32, allow_congestion: bool, cong_penalty: i32, highway_only: bool) -> Vec<i32> {
    const CW: usize = 270;
    const CN: usize = CW * CW;
    let mut pass_geom = vec![false; CN];
    let mut cell_pen = vec![0i32; CN];
    let scx = ((dst_gx / 3) as usize).min(CW - 1);
    let scy = ((dst_gy / 3) as usize).min(CW - 1);
    for cy in 0..CW {
        for cx in 0..CW {
            let mut ok_g = false;
            let mut l_cnt = [0u8; NL];
            let mut all_ok3 = true;
            for dy in 0..3 {
                let y = cy * 3 + dy;
                if y >= NY { continue; }
                for dx in 0..3 {
                    let x = cx * 3 + dx;
                    if x >= NX { continue; }
                    let i = y * NX + x;
                    if grid.board_ok[i] < 3 { all_ok3 = false; }
                    if grid.board_ok[i] >= min_ok && (is_rf || (!grid.rf_keepout[i] && (grid.fp_keepout_mask[i] & 0x1F) != 0x1F)) {
                        ok_g = true;
                        for l in 0..NL {
                            if l == 5 && (is_rf || !ALLOW_IN1.load(std::sync::atomic::Ordering::Relaxed)) { continue; }
                            if (grid.fp_keepout_mask[i] & fpk_bit(l)) == 0 {
                                let ni = l * NXY + i;
                                if grid.occ_fixed[ni] == 0 && grid.pad_ok_any[ni] && grid.occ_soft[ni] == 0 && grid.via_occ_soft[i] == 0 {
                                    l_cnt[l] += 1;
                                }
                            }
                        }
                    }
                }
            }
            let ci = cy * CW + cx;
            pass_geom[ci] = ok_g;
            let near_sd = (cx as i32 - scx as i32).abs().max((cy as i32 - scy as i32).abs()) <= 6;
            if near_sd || !ok_g {
                cell_pen[ci] = 0;
            } else {
                let max_c = *l_cnt.iter().max().unwrap_or(&0);
                let mut min_hist = i32::MAX;
                for l in 0..NL {
                    // In4.Cu (3) allowed outside RF/USB keepout masks
                    if l_cnt[l] >= 1 {
                        let i0 = (cy * 3) * NX + (cx * 3);
                        let h = grid.hist[l * NXY + i0] as i32;
                        if h < min_hist { min_hist = h; }
                    }
                }
                if min_hist == i32::MAX { min_hist = 60; }
                let mut p = if allow_congestion {
                    let c_blk = if max_c >= 2 { 0 } else if max_c == 1 { 15 } else { (cong_penalty / 4).clamp(25, 180) };
                    c_blk + (min_hist * 8).min(300)
                } else {
                    if max_c >= 2 { 0 } else if max_c == 1 { 25 } else { 400 }
                };
                if highway_only && !all_ok3 { p += 200; }
                cell_pen[ci] = p;
            }
        }
    }
    let mut dist = vec![1_000_000i32; CN];
    let sidx = scy * CW + scx;
    dist[sidx] = 0;
    let mut pq: BinaryHeap<std::cmp::Reverse<(i32, usize)>> = BinaryHeap::new();
    pq.push(std::cmp::Reverse((0, sidx)));
    let cdirs: [(i32, i32, i32); 8] = [
        (1, 0, 30), (-1, 0, 30), (0, 1, 30), (0, -1, 30),
        (1, 1, 42), (1, -1, 42), (-1, 1, 42), (-1, -1, 42),
    ];
    while let Some(std::cmp::Reverse((d, ci))) = pq.pop() {
        if d > dist[ci] { continue; }
        let cx = (ci % CW) as i32;
        let cy = (ci / CW) as i32;
        for &(dx, dy, w) in &cdirs {
            let nx = cx + dx;
            let ny = cy + dy;
            if nx < 0 || nx >= CW as i32 || ny < 0 || ny >= CW as i32 { continue; }
            let ni = ny as usize * CW + nx as usize;
            if !pass_geom[ni] { continue; }
            let nd = d + w + cell_pen[ni];
            if nd < dist[ni] {
                dist[ni] = nd;
                pq.push(std::cmp::Reverse((nd, ni)));
            }
        }
    }
    dist
}

fn route_edge(
    grid: &Grid,
    net: &NetInfo,
    src: &Port,
    dst: &Port,
    allow_congestion: bool,
    cong_penalty: i32,
    max_expanded: usize,
    edge_idx: usize,
    g_score: &mut Vec<i32>,
    parent: &mut Vec<i32>,
    seen: &mut Vec<u32>,
    stamp_id: u32,
    h2d_cache: &mut HashMap<(u16, usize), Vec<i32>>,
    highway_only: bool,
) -> Option<(Vec<Seg>, Vec<Via>)> {
    if src.layer == 99 || dst.layer == 99 {
        let p0 = if src.layer == 99 { dst } else { src };
        let (bx1, by1, bx2, by2) = net.plane_box?;
        let snode = idx(p0.layer, p0.gx, p0.gy);
        let my_st = stamp_id;
        seen[snode] = my_st;
        g_score[snode] = 0;
        parent[snode] = -1;
        let mut heap = BinaryHeap::new();
        heap.push(HeapItem { f: 0, g: 0, node: snode });
        let dirs8: [(i32, i32, i32); 8] = [
            (1, 0, 20), (-1, 0, 20), (0, 1, 20), (0, -1, 20),
            (1, 1, 28), (1, -1, 28), (-1, 1, 28), (-1, -1, 28),
        ];
        let hw = net.width.min(0.14) * 0.5;
        let clr = net.clearance;
        let cap = max_expanded.min(24_000);
        let mut exp = 0usize;
        const GOAL_TAG: usize = 1usize << 30;
        const GOAL_NOVIA_TAG: usize = 1usize << 29;
        while let Some(cur) = heap.pop() {
            if (cur.node & (GOAL_TAG | GOAL_NOVIA_TAG)) != 0 {
                let no_new_via = (cur.node & GOAL_NOVIA_TAG) != 0;
                let u = cur.node & !(GOAL_TAG | GOAL_NOVIA_TAG);
                let mut path = Vec::new();
                let mut c = u;
                loop {
                    path.push(c);
                    let pr = parent[c];
                    if pr < 0 { break; }
                    c = pr as usize;
                }
                path.reverse();
                let mut segs = Vec::new();
                let mut vias = Vec::new();
                let mut i = 0usize;
                while i + 1 < path.len() {
                    let a = path[i]; let b = path[i + 1];
                    let la = a / NXY; let lb = b / NXY;
                    let ax = ((a % NXY) % NX) as i32; let ay = ((a % NXY) / NX) as i32;
                    let bx = ((b % NXY) % NX) as i32; let by = ((b % NXY) / NX) as i32;
                    if la != lb {
                        if !grid.has_same_net_via(ax, ay, net.id) {
                            vias.push(Via { x: ax, y: ay, net_id: net.id, dia: VIA_DIA, drill: VIA_DRILL, clr, top_l: 0, bot_l: 4, fixed: false, edge_idx });
                        }
                        i += 1;
                        continue;
                    }
                    let dx = bx - ax; let dy = by - ay;
                    let sw = if (bx - p0.gx).abs().max((by - p0.gy).abs()) <= 5 { net.width.min(0.100) } else { net.width.min(0.140) };
                    let mut j = i + 1;
                    while j + 1 < path.len() {
                        let c0 = path[j]; let d0 = path[j + 1];
                        if c0 / NXY != la || d0 / NXY != la { break; }
                        let cx0 = ((c0 % NXY) % NX) as i32; let cy0 = ((c0 % NXY) / NX) as i32;
                        let dx0 = ((d0 % NXY) % NX) as i32; let dy0 = ((d0 % NXY) / NX) as i32;
                        let sw2 = if (dx0 - p0.gx).abs().max((dy0 - p0.gy).abs()) <= 5 { net.width.min(0.100) } else { net.width.min(0.140) };
                        if dx0 - cx0 == dx && dy0 - cy0 == dy && (sw2 - sw).abs() < 1e-6 { j += 1; } else { break; }
                    }
                    let ex = ((path[j] % NXY) % NX) as i32; let ey = ((path[j] % NXY) / NX) as i32;
                    segs.push(Seg { x1: ax, y1: ay, x2: ex, y2: ey, layer: la, net_id: net.id, width: sw, clr, fixed: false, edge_idx });
                    i = j;
                }
                let ux = ((u % NXY) % NX) as i32; let uy = ((u % NXY) / NX) as i32;
                // Always attach the goal via to this tap edge as well (deduplicated on export): if a sibling tap
                // that originally placed the via is later ripped up & relocated, this tap stays anchored (0 orphans!).
                if !no_new_via {
                    vias.push(Via { x: ux, y: uy, net_id: net.id, dia: VIA_DIA, drill: VIA_DRILL, clr, top_l: 0, bot_l: 4, fixed: false, edge_idx });
                }
                return Some((segs, vias));
            }
            let u = cur.node;
            if cur.g > g_score[u] { continue; }
            exp += 1;
            if exp > cap { return None; }
            let l = u / NXY;
            let rem = u % NXY;
            let x = (rem % NX) as i32;
            let y = (rem / NX) as i32;
            let xyi = xy_idx(x, y);
            // Check plane-tap goal: (A) share an existing same-net plane via (0 new vias!) or (B) drop 1 clean dogbone via into plane!
            let in_pbox = x >= bx1 && x <= bx2 && y >= by1 && y <= by2
                && !net.plane_excl.iter().any(|&(ex1, ey1, ex2, ey2)| x >= ex1 && x <= ex2 && y >= ey1 && y <= ey2);
            if in_pbox {
                if net.id == 999 && (x != p0.gx || y != p0.gy) && grid.has_same_net_anchor_on_layer(l, x, y, net.id) {
                    let gg = cur.g + 10;
                    heap.push(HeapItem { f: gg, g: gg, node: u | GOAL_NOVIA_TAG });
                } else if grid.has_same_net_via(x, y, net.id) {
                    // Only reuse if clean (no conflict with foreign nets when !allow_congestion)
                    if allow_congestion || !grid.has_via_conflict(x, y, net.id, VIA_DIA, VIA_DRILL, clr) {
                        let gg = cur.g + 15;
                        heap.push(HeapItem { f: gg, g: gg, node: u | GOAL_TAG });
                    }
                } else if !grid.rf_keepout[xyi] && grid.board_ok[xyi] == 3
                    && (grid.fp_keepout_mask[xyi] & (1u8 << 5)) == 0
                    && grid.via_clear_of_pads(x, y, net.id, VIA_R, DRILL_R, clr)
                    && (0..NL).all(|vl| grid.cell_clear_of_pads(vl, x, y, net.id, VIA_R, clr))
                {
                    let vst = grid.via_status_fast(x, y, net.id, VIA_DIA, VIA_DRILL, clr);
                    let vok = if allow_congestion { vst == 0 || vst >= 11 } else { vst == 0 };
                    if vok {
                        let own_d = (x - p0.gx).abs().max((y - p0.gy).abs());
                        let v_phalo = if own_d <= 2 { 0 } else { (grid.port_halo[idx(0, x, y)] as i32) + (grid.port_halo[idx(4, x, y)] as i32) };
                        let mut vpen = 340 + v_phalo * 3 + (grid.via_hist[xyi] as i32) * 55;
                        for vl in 0..NL { if vl != 3 { vpen += (grid.hist[idx(vl, x, y)] as i32) * 2; } }
                        if vst >= 11 {
                            let kv = (vst - 10) as i32;
                            vpen += (cong_penalty * 2).min(60000) * kv + (grid.via_hist[xyi] as i32) * 32;
                        }
                        let gg = cur.g + vpen;
                        heap.push(HeapItem { f: gg, g: gg, node: u | GOAL_TAG });
                    }
                }
            }
            // Expand 8 neighbors on current layer
            for &(dx, dy, sc) in &dirs8 {
                let nx = x + dx; let ny = y + dy;
                if nx < 4 || nx >= (NX as i32 - 4) || ny < 4 || ny >= (NY as i32 - 4) { continue; }
                let nxy = xy_idx(nx, ny);
                if grid.board_ok[nxy] < 1 || grid.rf_keepout[nxy] || (grid.fp_keepout_mask[nxy] & fpk_bit(l)) != 0 { continue; }
                let step_hw = if (nx - p0.gx).abs().max((ny - p0.gy).abs()) <= 5 { hw.min(0.050) } else { hw };
                if !grid.cell_clear_of_pads(l, nx, ny, net.id, step_hw, clr + 0.005) { continue; }
                if dx != 0 && dy != 0 && !grid.point_clear_of_pads(l, (x + nx) as f64 / (2.0 * SCALE), (y + ny) as f64 / (2.0 * SCALE), net.id, step_hw, clr + 0.005) { continue; }
                let mut cpen = 0i32;
                if allow_congestion {
                    let st = grid.step_status_fast(l, x, y, nx, ny, net.id, step_hw, clr);
                    if st == 2 || st == 3 { continue; }
                    if st >= 11 { cpen += ((st - 10) as i32) * cong_penalty; }
                } else if grid.has_step_conflict(l, x, y, nx, ny, net.id, step_hw, clr) {
                    continue;
                }
                let nn = idx(l, nx, ny);
                let ng = cur.g + sc + cpen + (grid.hist[nn] as i32) * 2 + (grid.port_halo[nn] as i32) / 2;
                if seen[nn] != my_st || ng < g_score[nn] {
                    seen[nn] = my_st;
                    g_score[nn] = ng;
                    parent[nn] = u as i32;
                    heap.push(HeapItem { f: ng, g: ng, node: nn });
                }
            }
            // If outside plane_box, also allow hopping layers via a clean via to traverse into plane_box
            if !in_pbox
                && !grid.rf_keepout[xyi] && grid.board_ok[xyi] == 3
                && (grid.fp_keepout_mask[xyi] & (1u8 << 5)) == 0
                && grid.via_clear_of_pads(x, y, net.id, VIA_R, DRILL_R, clr)
            {
                let vst = grid.via_status_fast(x, y, net.id, VIA_DIA, VIA_DRILL, clr);
                if (allow_congestion && (vst == 0 || vst >= 11)) || (!allow_congestion && vst == 0) {
                    let vpen = 320 + if vst >= 11 { ((vst - 10) as i32) * cong_penalty } else { 0 };
                    for nl in 0..NL {
                        if nl == l || !layer_allowed(nl, net) || (grid.fp_keepout_mask[xyi] & fpk_bit(nl)) != 0 { continue; }
                        if !grid.cell_clear_of_pads(nl, x, y, net.id, VIA_R, clr) { continue; }
                        let nn = idx(nl, x, y);
                        let ng = cur.g + vpen + (grid.hist[nn] as i32) * 2;
                        if seen[nn] != my_st || ng < g_score[nn] {
                            seen[nn] = my_st;
                            g_score[nn] = ng;
                            parent[nn] = u as i32;
                            heap.push(HeapItem { f: ng, g: ng, node: nn });
                        }
                    }
                }
            }
        }
        return None;
    }

    let mut heap = BinaryHeap::new();
    let start_node = idx(src.layer, src.gx, src.gy);
    let end_node = idx(dst.layer, dst.gx, dst.gy);
    if start_node == end_node {
        return Some((Vec::new(), Vec::new()));
    }

    let min_ok = if net.is_rf || net.is_power { 2 } else { 1 };
    let h2d_opt: Option<&Vec<i32>> = if allow_congestion {
        None
    } else {
        let h2d_key = (
            (min_ok as u16)
                | (if net.is_rf { 4 } else { 0 })
                | (if highway_only { 16 } else { 0 }),
            ((dst.gy / 3).clamp(0, 269) as usize) * 270 + ((dst.gx / 3).clamp(0, 269) as usize),
        );
        Some(h2d_cache.entry(h2d_key).or_insert_with(|| {
            build_h2d(grid, net.is_rf, min_ok, dst.gx, dst.gy, src.gx, src.gy, false, 0, highway_only)
        }))
    };
    // Expanding VPR-8 bounding-box corridor in negotiated PathFinder (3.6mm -> 6.5mm -> full-board; auto-widens past ANT2 keepout)
    let bb_pad: i32 = if !allow_congestion || highway_only || cong_penalty >= 3200 {
        999
    } else if cong_penalty >= 850 {
        160
    } else if cong_penalty >= 220 {
        112
    } else {
        68
    };
    let bb_x1 = (src.gx.min(dst.gx) - bb_pad).max(4);
    let bb_x2 = (src.gx.max(dst.gx) + bb_pad).min(NX as i32 - 5);
    let bb_y1 = (src.gy.min(dst.gy) - bb_pad).max(4);
    let bb_y2 = (src.gy.max(dst.gy) + bb_pad).min(NY as i32 - 5);
    let h_est = |x: i32, y: i32, l: usize| -> i32 {
        let dx = (x - dst.gx).abs();
        let dy = (y - dst.gy).abs();
        let diag = dx.min(dy);
        let straight = dx.max(dy) - diag;
        let oct = diag * 14 + straight * 10;
        let base = if let Some(h2d) = h2d_opt {
            let cx = ((x / 3) as usize).min(269);
            let cy = ((y / 3) as usize).min(269);
            let topo = (h2d[cy * 270 + cx] - 45).max(0);
            if topo < 900_000 { oct.max(topo) } else { oct }
        } else {
            oct
        };
        let dl = if l == dst.layer || dst.layer == 99 { 0 } else { 360 };
        let w = if allow_congestion { 225 } else { 160 };
        (base * w) / 100 + dl
    };

    let dirs: [(i32, i32, i32); 8] = [
        (1, 0, 10), (-1, 0, 10), (0, 1, 10), (0, -1, 10),
        (1, 1, 14), (1, -1, 14), (-1, 1, 14), (-1, -1, 14),
    ];
    let hw = net.width * 0.5;
    let clr = net.clearance;

    // Fast bidirectional reachability guard when congestion is disabled (runs BEFORE setting A* start_node!):
    // If either src or dst is trapped in a small disconnected pocket (<600 cells), return None in <0.1ms!
    if !allow_congestion {
        for &(seed, other, s_off) in &[(end_node, start_node, 1u32), (start_node, end_node, 2u32)] {
            let mut q = std::collections::VecDeque::new();
            let rev_stamp = stamp_id + s_off;
            seen[seed] = rev_stamp;
            q.push_back(seed);
            let mut cnt = 0usize;
            let mut hit = false;
            while let Some(u) = q.pop_front() {
                if u == other { hit = true; break; }
                cnt += 1;
                if cnt >= 1000 { break; }
                let l = u / NXY;
                let rem = u % NXY;
                let x = (rem % NX) as i32;
                let y = (rem / NX) as i32;
                for &(dx, dy, _) in &dirs {
                    let nx = x + dx;
                    let ny = y + dy;
                    if nx < 4 || nx >= (NX as i32 - 4) || ny < 4 || ny >= (NY as i32 - 4) { continue; }
                    let xyi = xy_idx(nx, ny);
                    if grid.board_ok[xyi] == 0 || (grid.rf_keepout[xyi] && (!net.is_rf || (l != 0 && l != dst.layer && l != src.layer))) { continue; }
                    if (grid.fp_keepout_mask[xyi] & fpk_bit(l)) != 0 { continue; }
                    let nnode = idx(l, nx, ny);
                    if seen[nnode] == rev_stamp { continue; }
                    let exit_r = (nx - src.gx).abs().max((ny - src.gy).abs()) <= 4 || (nx - dst.gx).abs().max((ny - dst.gy).abs()) <= 4;
                    let r_hw = if exit_r && !net.is_rf && !net.is_diff { hw.min(0.047) } else { hw };
                    if nnode != other && !grid.cell_clear_of_pads(l, nx, ny, net.id, r_hw, clr) { continue; }
                    if nnode != other && u != seed && ((nx - x).abs() > 0 && (ny - y).abs() > 0 || (nx - x).abs() == 2 || (ny - y).abs() == 2) {
                        if !grid.point_clear_of_pads(l, (x + nx) as f64 / (2.0 * SCALE), (y + ny) as f64 / (2.0 * SCALE), net.id, r_hw, clr) { continue; }
                    }
                    if grid.has_step_conflict(l, x, y, nx, ny, net.id, r_hw, clr) { continue; }
                    seen[nnode] = rev_stamp;
                    q.push_back(nnode);
                }
                let xyi = xy_idx(x, y);
                let reuse_v = grid.has_same_net_via(x, y, net.id);
                if reuse_v || (!grid.rf_keepout[xyi] && grid.board_ok[xyi] == 3
                    && (grid.fp_keepout_mask[xyi] & (1u8 << 5)) == 0
                    && grid.via_clear_of_pads(x, y, net.id, VIA_R, DRILL_R, clr)
                    && !grid.has_via_conflict(x, y, net.id, VIA_DIA, VIA_DRILL, clr))
                {
                    for nl in 0..NL {
                        if nl == l || !layer_allowed(nl, net) || (grid.fp_keepout_mask[xyi] & fpk_bit(nl)) != 0 { continue; }
                        if !reuse_v && !grid.cell_clear_of_pads(nl, x, y, net.id, VIA_R, clr) { continue; }
                        let nnode = idx(nl, x, y);
                        if seen[nnode] != rev_stamp {
                            seen[nnode] = rev_stamp;
                            q.push_back(nnode);
                        }
                    }
                }
            }
            if cnt < 55 && !hit {
                return None;
            }
        }
    }

    if !allow_congestion {
        if !can_escape(grid, net, src, dst, false, seen, stamp_id + 3) { return None; }
        if !can_escape(grid, net, dst, src, false, seen, stamp_id + 4) { return None; }
    }
    let astar_stamp = stamp_id + 5;
    let closed_stamp = stamp_id + 6;
    seen[start_node] = astar_stamp;
    g_score[start_node] = 0;
    parent[start_node] = -1;
    heap.push(HeapItem {
        f: h_est(src.gx, src.gy, src.layer),
        g: 0,
        node: start_node,
    });

    let mut expanded = 0usize;

    let mut min_y = src.gy; let mut max_y = src.gy;
    let mut min_x = src.gx; let mut max_x = src.gx;
    let mut l_mask_vis = 0u8;
    while let Some(HeapItem { f: _, g, node }) = heap.pop() {
        if seen[node] == closed_stamp || g > g_score[node] {
            continue;
        }
        seen[node] = closed_stamp;
        if node == end_node {
            let mut path = Vec::new();
            let mut cur = node as i32;
            while cur >= 0 {
                path.push(cur as usize);
                cur = parent[cur as usize];
            }
            path.reverse();
            let mut segs = Vec::new();
            let mut vias = Vec::new();
            let mut i = 0usize;
            while i + 1 < path.len() {
                let a = path[i];
                let la = a / NXY;
                let rem_a = a % NXY;
                let ax = (rem_a % NX) as i32;
                let ay = (rem_a / NX) as i32;

                let b = path[i + 1];
                let lb = b / NXY;
                let rem_b = b % NXY;
                let bx = (rem_b % NX) as i32;
                let by = (rem_b / NX) as i32;

                if la != lb {
                    if !grid.has_fixed_same_net_via(ax, ay, net.id) {
                        vias.push(Via {
                            x: ax,
                            y: ay,
                            net_id: net.id,
                            dia: VIA_DIA,
                            drill: VIA_DRILL,
                            clr,
                            top_l: 0,
                            bot_l: 4,
                            fixed: false,
                            edge_idx,
                        });
                    }
                    i += 1;
                    continue;
                }
                let dx = bx - ax;
                let dy = by - ay;
                let step_w = |sx2: i32, sy2: i32| -> f64 {
                    let is_ex = !net.is_rf && !net.is_diff
                        && ((sx2 - src.gx).abs().max((sy2 - src.gy).abs()) <= 5
                            || (sx2 - dst.gx).abs().max((sy2 - dst.gy).abs()) <= 5);
                    if is_ex { net.width.min(0.094) } else { net.width }
                };
                let seg_w = step_w(bx, by);
                let mut j = i + 1;
                while j + 1 < path.len() {
                    let c = path[j];
                    let d = path[j + 1];
                    let lc = c / NXY;
                    let ld = d / NXY;
                    if lc != la || ld != la {
                        break;
                    }
                    let rc = c % NXY;
                    let rd = d % NXY;
                    let cx = (rc % NX) as i32;
                    let cy = (rc / NX) as i32;
                    let ex = (rd % NX) as i32;
                    let ey = (rd / NX) as i32;
                    if ex - cx == dx && ey - cy == dy && (step_w(ex, ey) - seg_w).abs() < 1e-6 {
                        j += 1;
                    } else {
                        break;
                    }
                }
                let end_c = path[j] % NXY;
                segs.push(Seg {
                    x1: ax,
                    y1: ay,
                    x2: (end_c % NX) as i32,
                    y2: (end_c / NX) as i32,
                    layer: la,
                    net_id: net.id,
                    width: seg_w,
                    clr,
                    fixed: false,
                    edge_idx,
                });
                i = j;
            }
            return Some((segs, vias));
        }

        expanded += 1;
        if expanded > max_expanded {
            break;
        }

        let l = node / NXY;
        let rem = node % NXY;
        let x = (rem % NX) as i32;
        let y = (rem / NX) as i32;
        min_y = min_y.min(y); max_y = max_y.max(y);
        min_x = min_x.min(x); max_x = max_x.max(x);
        l_mask_vis |= 1u8 << l;

        let near_term = (x - src.gx).abs().max((y - src.gy).abs()) <= 9
            || (x - dst.gx).abs().max((y - dst.gy).abs()) <= 9;
        let zv = is_zero_via_net(net, src.layer, dst.layer);
        let layer_penalty = if net.is_rf || zv {
            if l == src.layer || l == dst.layer { 0 } else { 40 }
        } else if near_term {
            match l { 1 | 2 => 0, 3 => 1, 5 => 4, _ => 2 }
        } else {
            // 8L JLC08101H-3313: In1.Cu(L2 GND) & In6.Cu(L7 GND) carry STRICTLY ZERO tracks (100% solid RF GND);
            // In4.Cu(l=5) leaves ALL 8 high-current PDN islands 100% zero-track & carries sparse overflow only.
            match l { 1 | 2 => 0, 3 => 1, 4 => 3, 0 => 5, 5 => 7, _ => 11 }
        };

        let cur_open = grid.seg_near[node] == 0 && grid.via_near[xy_idx(x, y)] == 0 && grid.pad_ok_any[node]
            && (x - src.gx).abs().max((y - src.gy).abs()) > 4 && (x - dst.gx).abs().max((y - dst.gy).abs()) > 4;
        for &(dx, dy, base_step) in &dirs {
            let mut nx = x + dx;
            let mut ny = y + dy;
            let mut step_mult = 1i32;
            if cur_open {
                let jx = x + dx * 2;
                let jy = y + dy * 2;
                if jx >= 4 && jx < (NX as i32 - 4) && jy >= 4 && jy < (NY as i32 - 4)
                    && nx >= 4 && nx < (NX as i32 - 4) && ny >= 4 && ny < (NY as i32 - 4)
                    && (jx - dst.gx).abs().max((jy - dst.gy).abs()) > 4
                {
                    let mxy = xy_idx(nx, ny);
                    let jxy = xy_idx(jx, jy);
                    let mn = idx(l, nx, ny);
                    let jn = idx(l, jx, jy);
                    let min_ok_j = if net.is_rf || net.is_power { 2 } else { 1 };
                    let m_ok = grid.board_ok[mxy] >= min_ok_j && (!grid.rf_keepout[mxy] || (net.is_rf && (l == 0 || l == dst.layer || l == src.layer)))
                        && (grid.fp_keepout_mask[mxy] & fpk_bit(l)) == 0 && grid.seg_near[mn] == 0 && grid.via_near[mxy] == 0 && grid.pad_ok_any[mn];
                    let j_ok = grid.board_ok[jxy] >= min_ok_j && (!grid.rf_keepout[jxy] || (net.is_rf && (l == 0 || l == dst.layer || l == src.layer)))
                        && (grid.fp_keepout_mask[jxy] & fpk_bit(l)) == 0 && grid.seg_near[jn] == 0 && grid.via_near[jxy] == 0 && grid.pad_ok_any[jn];
                    if m_ok && j_ok && grid.port_halo[mn] == 0 && grid.port_halo[jn] == 0 {
                        nx = jx;
                        ny = jy;
                        step_mult = 2;
                    }
                }
            }
            if nx < bb_x1 || nx > bb_x2 || ny < bb_y1 || ny > bb_y2 {
                continue;
            }
            let xyi = xy_idx(nx, ny);
            let min_ok = if net.is_rf || net.is_power { 2 } else { 1 };
            if grid.board_ok[xyi] < min_ok {
                continue;
            }
            if grid.rf_keepout[xyi] && (!net.is_rf || (l != 0 && l != dst.layer && l != src.layer)) {
                continue;
            }
            if (grid.fp_keepout_mask[xyi] & fpk_bit(l)) != 0 {
                continue;
            }
            let nnode = idx(l, nx, ny);
            let exit_p = (nx - src.gx).abs().max((ny - src.gy).abs()) <= 5 || (nx - dst.gx).abs().max((ny - dst.gy).abs()) <= 5;
            let p_hw = if exit_p && !net.is_rf && !net.is_diff { hw.min(0.047) } else { hw };
            if nnode != end_node && !grid.cell_clear_of_pads(l, nx, ny, net.id, p_hw, clr) {
                continue;
            }
            if !(p_hw <= 0.150 && clr <= 0.200 && grid.pad_ok_any[nnode] && grid.pad_ok_any[node])
                && nnode != end_node && node != start_node
                && ((nx - x).abs() > 0 && (ny - y).abs() > 0 || (nx - x).abs() == 2 || (ny - y).abs() == 2)
            {
                if !grid.point_clear_of_pads(l, (x + nx) as f64 / (2.0 * SCALE), (y + ny) as f64 / (2.0 * SCALE), net.id, p_hw, clr) {
                    continue;
                }
            }
            let (conf_k, hit_rf): (i32, bool) = if allow_congestion {
                let st = grid.step_status_fast(l, x, y, nx, ny, net.id, p_hw, clr);
                if st == 2 || (!net.is_rf && st == 3) { continue; }
                (if st >= 11 { (st - 10) as i32 } else if st == 3 { 1 } else { 0 }, st == 3)
            } else {
                if grid.has_step_conflict(l, x, y, nx, ny, net.id, p_hw, clr) { continue; }
                (0, false)
            };
            let mut step = (base_step + layer_penalty) * step_mult;
            if l == 1 && dy != 0 { step += 7 * step_mult; }
            if l == 2 && dx != 0 { step += 7 * step_mult; }
            if l == 0 && !zv && !near_term && dy != 0 { step += 4 * step_mult; }
            if l == 4 && !zv && !near_term && dx != 0 { step += 4 * step_mult; }
            
            let near_own = (nx - src.gx).abs().max((ny - src.gy).abs()) <= 6 || (nx - dst.gx).abs().max((ny - dst.gy).abs()) <= 6;
            if !near_own {
                let ph = grid.port_halo[nnode] as i32;
                step += if allow_congestion { ph >> 1 } else { ph };
            }
            if hit_rf { step += 2500; }
            if conf_k > 0 {
                // True occupancy-weighted McMurchie-Ebeling PathFinder: prevents 3+ net pileups in $O(1)$!
                step += conf_k * (cong_penalty + (grid.hist[nnode] as i32) * 2) + (grid.hist[nnode] as i32);
            } else if allow_congestion {
                step += (grid.hist[nnode] as i32) * 2;
            }

            let ng = g + step;
            if seen[nnode] == closed_stamp { continue; }
            if seen[nnode] != astar_stamp || ng < g_score[nnode] {
                seen[nnode] = astar_stamp;
                g_score[nnode] = ng;
                parent[nnode] = node as i32;
                let h_v = h_est(nx, ny, l);
                heap.push(HeapItem {
                    f: ng + h_v,
                    g: ng,
                    node: nnode,
                });
            }
        }

        let xyi = xy_idx(x, y);
        let reuse_via = grid.has_same_net_via(x, y, net.id);
        let rf_no_via = is_zero_via_net(net, src.layer, dst.layer);
        if !rf_no_via && (reuse_via || (!grid.rf_keepout[xyi]
            && grid.board_ok[xyi] == 3
            && (grid.fp_keepout_mask[xyi] & (1u8 << 5)) == 0
            && grid.via_clear_of_pads(x, y, net.id, VIA_R, DRILL_R, clr)))
        {
            let (vconf_k, vhit_rf): (i32, bool) = if reuse_via {
                (0, false)
            } else if allow_congestion {
                let vst = grid.via_status_fast(x, y, net.id, VIA_DIA, VIA_DRILL, clr);
                if vst == 2 || (!net.is_rf && vst == 3) { continue; }
                (if vst >= 11 { (vst - 10) as i32 } else if vst == 3 { 1 } else { 0 }, vst == 3)
            } else {
                if grid.has_via_conflict(x, y, net.id, VIA_DIA, VIA_DRILL, clr) { continue; }
                (0, false)
            };
            // Prevent placing two vias on the same A* path closer than 0.467 mm (hole_to_hole >= 0.267 mm for 0.15mm drills)
            if !reuse_via {
                let mut too_close_anc = false;
                let mut anc = node as i32;
                let mut hops = 0;
                while anc >= 0 && hops < 24 {
                    let p_anc = parent[anc as usize];
                    if p_anc < 0 { break; }
                    let al = (anc as usize) / NXY;
                    let pl = (p_anc as usize) / NXY;
                    if al != pl {
                        let arem = (anc as usize) % NXY;
                        let ax = (arem % NX) as i32;
                        let ay = (arem / NX) as i32;
                        let d2 = (x - ax) * (x - ax) + (y - ay) * (y - ay);
                        if d2 > 0 && d2 < 50 {
                            too_close_anc = true;
                            break;
                        }
                    }
                    anc = p_anc;
                    hops += 1;
                }
                if too_close_anc { continue; }
            }
            let own_vd = (x - src.gx).abs().max((y - src.gy).abs()).min((x - dst.gx).abs().max((y - dst.gy).abs()));
            let v_phalo = if own_vd <= 3 { 0 } else { ((grid.port_halo[idx(0, x, y)] as i32) + (grid.port_halo[idx(4, x, y)] as i32)) * 2 };
            let base_vc = if dst.layer == 99 { 52 } else { 440 };
            let mut vcost = if reuse_via { 4 } else { base_vc + v_phalo + (grid.via_hist[xyi] as i32) * 28 };
            if vhit_rf { vcost += 2500; }
            if vconf_k > 0 {
                vcost += vconf_k * ((cong_penalty * 2).min(60000) + (grid.via_hist[xyi] as i32) * 32);
            }
            for nl in 0..NL {
                if nl == l || !layer_allowed(nl, net) { continue; }
                if (grid.fp_keepout_mask[xyi] & fpk_bit(nl)) != 0 {
                    continue;
                }
                if !reuse_via && !grid.cell_clear_of_pads(nl, x, y, net.id, VIA_R, clr) {
                    continue;
                }
                let nnode = idx(nl, x, y);
                let ng = g + vcost + if nl == 5 { 6 } else if nl == 3 { 4 } else { 0 };
                if seen[nnode] == closed_stamp { continue; }
                if seen[nnode] != astar_stamp || ng < g_score[nnode] {
                    seen[nnode] = astar_stamp;
                    g_score[nnode] = ng;
                    parent[nnode] = node as i32;
                    let h_v = h_est(x, y, nl);
                    heap.push(HeapItem {
                        f: ng + h_v,
                        g: ng,
                        node: nnode,
                    });
                }
            }
        }
    }
    let _ = (min_x, max_x, min_y, max_y, l_mask_vis);
    if edge_idx == 22 && max_expanded == 240_000 { eprintln!("  E22_P0 y={}..{} h_src={} h_br={} h_no={}", min_y, max_y, h_est(src.gx,src.gy,src.layer), h_est(390,425,1), h_est(390,250,1)); }
    let _ = edge_idx;
    None
}

fn main() {
    let args: Vec<String> = env::args().collect();
    if args.len() != 3 && args.len() != 4 {
        eprintln!("Usage: charm_router <in.txt> <out.txt> [extra_edges.txt]");
        std::process::exit(1);
    }
    let finish_extra: Option<&str> = if args.len() == 4 { Some(&args[3]) } else { None };
    if env::var("CHARM_ALLOW_IN1").ok().as_deref() == Some("1") {
        ALLOW_IN1.store(true, std::sync::atomic::Ordering::Relaxed);
    }
    let f = File::open(&args[1]).expect("open input");
    let reader = BufReader::new(f);

    let mut board_ok = vec![0u8; NXY];
    
    let mut rf_keepout = vec![false; NXY];
    let mut fp_keepout_mask = vec![0u8; NXY];
    let mut pads = Vec::new();
    let mut nets: BTreeMap<u32, NetInfo> = BTreeMap::new();
    let mut ports_by_net: BTreeMap<u32, Vec<Port>> = BTreeMap::new();
    let mut pre_segs: Vec<Seg> = Vec::new();
    let mut pre_vias: Vec<Via> = Vec::new();

    for line in reader.lines() {
        let l = line.unwrap();
        let t: Vec<&str> = l.split('\t').collect();
        if t.is_empty() { continue; }
        match t[0] {
            "CELL" => {
                let x: usize = t[1].parse().unwrap();
                let y: usize = t[2].parse().unwrap();
                let ok: u8 = t[3].parse().unwrap();
                let rf: u8 = t[4].parse().unwrap();
                let mut fpk: u8 = if t.len() > 5 { t[5].parse().unwrap() } else { 0 };
                // Keep In4.Cu (layer 3, L5) 100% solid GND under RF keepouts; non-RF/USB/PDN signals
                // may use In4.Cu only as a heavily-penalized sparse overflow layer outside RF/USB halos!
                let _ = (x, y);
                if rf != 0 { fpk |= 1u8 << 3; }
                board_ok[y * NX + x] = ok;
                rf_keepout[y * NX + x] = rf != 0;
                fp_keepout_mask[y * NX + x] = fpk;
            }
            "NET" => {
                let id: u32 = t[1].parse().unwrap();
                let name = t[2].to_string();
                let is_rf = t[5] == "1";
                let is_power = t[6] == "1";
                let is_diff = t[7] == "1";
                let w0: f64 = t[3].parse().unwrap();
                let c0: f64 = t[4].parse().unwrap();
                let width = if !is_rf && !is_power && !is_diff { w0.max(0.0904) } else { w0 };
                let clearance = if is_rf { c0.max(0.205) } else if is_power { c0.max(0.105) } else if is_diff { c0.max(0.115) } else { c0.max(0.091) };
                nets.insert(id, NetInfo { id, name, width, clearance, is_rf, is_power, is_diff, plane_box: None, plane_excl: Vec::new() });
            }
            "PLANE" => {
                let id: u32 = t[1].parse().unwrap();
                let x1 = (t[2].parse::<f64>().unwrap() * SCALE).ceil() as i32;
                let y1 = (t[3].parse::<f64>().unwrap() * SCALE).ceil() as i32;
                let x2 = (t[4].parse::<f64>().unwrap() * SCALE).floor() as i32;
                let y2 = (t[5].parse::<f64>().unwrap() * SCALE).floor() as i32;
                if let Some(ni) = nets.get_mut(&id) {
                    ni.plane_box = Some((x1, y1, x2, y2));
                }
            }
            "PLANE_EXCL" => {
                let id: u32 = t[1].parse().unwrap();
                let x1 = (t[2].parse::<f64>().unwrap() * SCALE).floor() as i32;
                let y1 = (t[3].parse::<f64>().unwrap() * SCALE).floor() as i32;
                let x2 = (t[4].parse::<f64>().unwrap() * SCALE).ceil() as i32;
                let y2 = (t[5].parse::<f64>().unwrap() * SCALE).ceil() as i32;
                if let Some(ni) = nets.get_mut(&id) {
                    ni.plane_excl.push((x1, y1, x2, y2));
                }
            }
            "PAD" => {
                pads.push(Pad {
                    net_id: t[1].parse().unwrap(),
                    x1: t[2].parse().unwrap(),
                    y1: t[3].parse().unwrap(),
                    x2: t[4].parse().unwrap(),
                    y2: t[5].parse().unwrap(),
                    layer_mask: { let m: u8 = t[6].parse().unwrap(); if (m & 0x06) != 0 { m | (1u8 << 5) } else { m } },
                    clr: { let c0: f64 = if t.len() > 7 { t[7].parse().unwrap() } else { 0.095 }; if (c0 - 0.094).abs() < 0.001 { 0.092 } else { c0 } },
                });
            }
            "PRESEG" => {
                pre_segs.push(Seg {
                    x1: (t[3].parse::<f64>().unwrap() * SCALE).round() as i32,
                    y1: (t[4].parse::<f64>().unwrap() * SCALE).round() as i32,
                    x2: (t[5].parse::<f64>().unwrap() * SCALE).round() as i32,
                    y2: (t[6].parse::<f64>().unwrap() * SCALE).round() as i32,
                    layer: t[2].parse().unwrap(),
                    net_id: t[1].parse().unwrap(),
                    width: t[7].parse().unwrap(),
                    clr: { let c0: f64 = t[8].parse().unwrap(); if (c0 - 0.094).abs() < 0.001 { 0.092 } else { c0 } },
                    fixed: true,
                    edge_idx: usize::MAX,
                });
            }
            "PREVIA" => {
                pre_vias.push(Via {
                    x: (t[2].parse::<f64>().unwrap() * SCALE).round() as i32,
                    y: (t[3].parse::<f64>().unwrap() * SCALE).round() as i32,
                    net_id: t[1].parse().unwrap(),
                    dia: t[4].parse().unwrap(),
                    drill: t[5].parse().unwrap(),
                    clr: { let c0: f64 = t[6].parse().unwrap(); if (c0 - 0.094).abs() < 0.001 { 0.092 } else { c0 } },
                    top_l: if t.len() > 7 { t[7].parse().unwrap() } else { 0 },
                    bot_l: if t.len() > 8 { t[8].parse().unwrap() } else { 4 },
                    fixed: true,
                    edge_idx: usize::MAX,
                });
            }
            "PORT" => {
                let net_id: u32 = t[1].parse().unwrap();
                ports_by_net.entry(net_id).or_default().push(Port {
                    gx: t[2].parse().unwrap(),
                    gy: t[3].parse().unwrap(),
                    layer: t[4].parse().unwrap(),
                });
            }
            _ => {}
        }
    }

    let mut grid = Grid::new(board_ok, rf_keepout, fp_keepout_mask, pads);
    for (&nid, ni) in &nets { if ni.is_rf { grid.rf_nets.insert(nid); } }
    for (&nid, plist) in &ports_by_net {
        if nets[&nid].plane_box.is_some() { continue; }
        for p in plist {
            if p.layer >= NL { continue; }
            for dy in -6..=6i32 {
                for dx in -6..=6i32 {
                    let gx = p.gx + dx; let gy = p.gy + dy;
                    if gx < 0 || gx >= NX as i32 || gy < 0 || gy >= NY as i32 { continue; }
                    let d = dx.abs().max(dy.abs());
                    let pen = if d <= 2 { 160u16 } else if d <= 3 { 90u16 } else if d <= 5 { 35u16 } else { 12u16 };
                    let hi = idx(p.layer, gx, gy);
                    if pen > grid.port_halo[hi] { grid.port_halo[hi] = pen; }
                }
            }
        }
    }
    for s in &pre_segs {
        if let Some(ni) = nets.get(&s.net_id) {
            let halo = if ni.is_rf {
                11
            } else if ni.is_diff && (s.layer == 2 || s.layer == 4) {
                3
            } else {
                0
            };
            if halo > 0 {
                let x0 = (s.x1.min(s.x2) - halo).max(0) as usize;
                let x1 = (s.x1.max(s.x2) + halo).min(NX as i32 - 1) as usize;
                let y0 = (s.y1.min(s.y2) - halo).max(0) as usize;
                let y1 = (s.y1.max(s.y2) + halo).min(NY as i32 - 1) as usize;
                for yy in y0..=y1 {
                    for xx in x0..=x1 {
                        grid.fp_keepout_mask[yy * NX + xx] |= 1u8 << 3;
                    }
                }
            }
        }
    }
    for s in pre_segs { grid.add_seg(s); }
    for v in pre_vias { grid.add_via(v); }

    let mut all_edges: Vec<(u32, usize, usize, f64)> = Vec::new();
    let mut gnd_tap_edges: Vec<(u32, usize, usize)> = Vec::new();
    for (&nid, plist) in ports_by_net.iter_mut() {
        if nets[&nid].plane_box.is_some() {
            if plist.is_empty() { continue; }
            let real_n = plist.len();
            plist.push(Port { gx: 0, gy: 0, layer: 99 });
            for i in 0..real_n {
                if nid == 999 {
                    // Stage 2 100% monotone GND PLANETAP + stitched F.Cu/B.Cu CPWG pours into unbroken In1+In4 GND
                    gnd_tap_edges.push((nid, i, real_n));
                } else {
                    all_edges.push((nid, i, real_n, 2.5));
                }
            }
            continue;
        }
        if plist.len() < 2 { continue; }
        let n = plist.len();
        let mut in_mst = vec![false; n];
        in_mst[0] = true;
        for _ in 1..n {
            let mut best = (0usize, 0usize, f64::MAX);
            for i in 0..n {
                if !in_mst[i] { continue; }
                for j in 0..n {
                    if in_mst[j] { continue; }
                    let d = ((plist[i].gx - plist[j].gx) as f64).hypot((plist[i].gy - plist[j].gy) as f64);
                    if d < best.2 {
                        best = (i, j, d);
                    }
                }
            }
            in_mst[best.1] = true;
            all_edges.push((nid, best.0, best.1, best.2));
        }
    }

    // Route all nets including power nets (priority 3 after RF=0, display/cam=1, signals=2)
    eprintln!("Total routed edges count (signals + power): {}", all_edges.len());
    all_edges.sort_by(|a, b| {
        let na = &nets[&a.0];
        let nb = &nets[&b.0];
        let is_hard_prio = |s: &str| matches!(s, "USB_CC1" | "USB_CC2" | "I2C_SCL" | "SPI_Q" | "I2S_DIN" | "MODEM_EN" | "GNSS_PWR_EN" | "XTAL_N" | "+VBUS");
        let pa = if a.2 != usize::MAX && ports_by_net[&a.0][a.2].layer == 99 { 7 }
            else if na.is_rf { 0 }
            else if is_zero_via_crit(na.name.as_str(), false) || na.name == "U13_CT" || is_hard_prio(na.name.as_str()) { 1 }
            else if na.is_diff || (na.is_power && na.width >= 0.15) || na.name.starts_with("SPK_") || na.name.starts_with("FB_3V") || na.name == "BOOT_PAD" { 2 }
            else if na.name.starts_with("MIPI_") || na.name.starts_with("HX_QSPI_") || na.name.starts_with("SPI_") || na.name.starts_with("SPI3_") || na.name.starts_with("OLED_") || na.name.starts_with("EMMC_") || na.name == "LCD_TE" { 3 }
            else if na.name.starts_with("CAM_") || na.name.starts_with("USB_") || na.name.starts_with("EG_") || na.name.starts_with("SIM_") || na.name.starts_with("USIM_") || na.name.starts_with("XTAL_") || na.name.starts_with("FB_3V") || na.name.starts_with("MODEM_") || na.name.starts_with("I2S_") || na.name.starts_with("SPK_") || na.name.starts_with("IMU_") || na.name.starts_with("GNSS_") || na.name.starts_with("RF_SW_") || na.name.starts_with("SW") || na.name.starts_with("DSI_") || na.name.starts_with("CHG_") || na.name.starts_with("BQ_") || na.name == "BOOT_PAD" || na.name == "CHIP_PU" || na.name == "DISP_PWR_EN" || na.name == "EXP_INT_N" { 4 }
            else if na.is_power { 5 }
            else { 6 };
        let pb = if b.2 != usize::MAX && ports_by_net[&b.0][b.2].layer == 99 { 7 }
            else if nb.is_rf { 0 }
            else if is_zero_via_crit(nb.name.as_str(), false) || nb.name == "U13_CT" || is_hard_prio(nb.name.as_str()) { 1 }
            else if nb.is_diff || (nb.is_power && nb.width >= 0.15) || nb.name.starts_with("SPK_") || nb.name.starts_with("FB_3V") || nb.name == "BOOT_PAD" { 2 }
            else if nb.name.starts_with("MIPI_") || nb.name.starts_with("HX_QSPI_") || nb.name.starts_with("SPI_") || nb.name.starts_with("SPI3_") || nb.name.starts_with("OLED_") || nb.name.starts_with("EMMC_") || nb.name == "LCD_TE" { 3 }
            else if nb.name.starts_with("CAM_") || nb.name.starts_with("USB_") || nb.name.starts_with("EG_") || nb.name.starts_with("SIM_") || nb.name.starts_with("USIM_") || nb.name.starts_with("XTAL_") || nb.name.starts_with("FB_3V") || nb.name.starts_with("MODEM_") || nb.name.starts_with("I2S_") || nb.name.starts_with("SPK_") || nb.name.starts_with("IMU_") || nb.name.starts_with("GNSS_") || nb.name.starts_with("RF_SW_") || nb.name.starts_with("SW") || nb.name.starts_with("DSI_") || nb.name.starts_with("CHG_") || nb.name.starts_with("BQ_") || nb.name == "BOOT_PAD" || nb.name == "CHIP_PU" || nb.name == "DISP_PWR_EN" || nb.name == "EXP_INT_N" { 4 }
            else if nb.is_power { 5 }
            else { 6 };
        pa.cmp(&pb).then_with(|| a.3.partial_cmp(&b.3).unwrap_or(Ordering::Equal)).then_with(|| a.0.cmp(&b.0)).then_with(|| a.1.cmp(&b.1)).then_with(|| a.2.cmp(&b.2))
    });

    let mut g_score = vec![0i32; NL * NXY];
    let mut parent = vec![-1i32; NL * NXY];
    let mut seen = vec![0u32; NL * NXY];
    let mut stamp_id = 4u32;
    let mut h2d_cache: HashMap<(u16, usize), Vec<i32>> = HashMap::new();

        let update_halo = |g: &mut Grid, p: &Port, delta: i16| {
        if p.layer >= NL { return; }
        for dy in -4..=4i32 {
            for dx in -4..=4i32 {
                let gx = p.gx + dx; let gy = p.gy + dy;
                if gx < 0 || gx >= NX as i32 || gy < 0 || gy >= NY as i32 { continue; }
                let d = dx.abs().max(dy.abs());
                let pen = if d <= 1 { 160i16 } else if d <= 2 { 90i16 } else if d <= 3 { 35i16 } else { 12i16 };
                let hi = idx(p.layer, gx, gy);
                if delta > 0 { g.port_halo[hi] = g.port_halo[hi].saturating_add(pen as u16); }
                else { g.port_halo[hi] = g.port_halo[hi].saturating_sub(pen as u16); }
            }
        }
    };
    let mut edge_routes: Vec<Option<(Vec<Seg>, Vec<Via>, Vec<usize>, Vec<usize>)>> = vec![None; all_edges.len()];

    let edge_conflicts = |g: &Grid, er: &Option<(Vec<Seg>, Vec<Via>, Vec<usize>, Vec<usize>)>, nid: u32| -> bool {
        let Some((segs, vias, _, _)) = er else { return true; };
        for s in segs { if !g.seg_all_conflicts(s).is_empty() { return true; } }
        for (i, v) in vias.iter().enumerate() {
            if !g.via_step_clear(v.x, v.y, nid, v.dia, v.drill, v.clr).is_empty() { return true; }
            for vj in &vias[i + 1..] {
                let d2 = (v.x - vj.x) * (v.x - vj.x) + (v.y - vj.y) * (v.y - vj.y);
                if d2 > 0 && d2 < 50 { return true; }
            }
        }
        false
    };
    // ── Phase 1: Pass 0 (clean, 0-congestion routing) ──
    let t_pf = std::time::Instant::now();
    let mut prev_gnd_loaded: Vec<Option<(Vec<Seg>, Vec<Via>)>> = Vec::new();
    let name_to_nid: HashMap<String, u32> = nets.iter().map(|(&id, ni)| (ni.name.clone(), id)).collect();
    if let Some(ext_p) = finish_extra {
        if let Ok(ef) = File::open(ext_p) {
            for line in BufReader::new(ef).lines().flatten() {
                let t: Vec<&str> = line.split('\t').collect();
                if t.len() >= 8 && t[0] == "EXTRA" {
                    if let Some(&nid) = name_to_nid.get(t[1]) {
                        let x1: f64 = t[2].parse().unwrap();
                        let y1: f64 = t[3].parse().unwrap();
                        let l1: usize = t[4].parse().unwrap();
                        let x2: f64 = t[5].parse().unwrap();
                        let y2: f64 = t[6].parse().unwrap();
                        let l2: usize = t[7].parse().unwrap();
                        let gx1 = (x1 * SCALE).round() as i32;
                        let gy1 = (y1 * SCALE).round() as i32;
                        let gx2 = (x2 * SCALE).round() as i32;
                        let gy2 = (y2 * SCALE).round() as i32;
                        let pl = ports_by_net.entry(nid).or_default();
                        let ia = pl.iter().position(|p| p.layer == l1 && (p.gx - gx1).abs() <= 1 && (p.gy - gy1).abs() <= 1)
                            .unwrap_or_else(|| { pl.push(Port { gx: gx1, gy: gy1, layer: l1 }); pl.len() - 1 });
                        let ib = pl.iter().position(|p| p.layer == l2 && (p.gx - gx2).abs() <= 1 && (p.gy - gy2).abs() <= 1)
                            .unwrap_or_else(|| { pl.push(Port { gx: gx2, gy: gy2, layer: l2 }); pl.len() - 1 });
                        if ia != ib {
                            let d = ((x2 - x1).powi(2) + (y2 - y1).powi(2)).sqrt();
                            all_edges.push((nid, ia, ib, d));
                        }
                    }
                }
            }
        }
    }
    let n_edges = all_edges.len();
    edge_routes.resize(n_edges, None);
    let mut conflict_cnt_init: Option<usize> = None;
    if finish_extra.is_some() {
        prev_gnd_loaded.resize(gnd_tap_edges.len(), None);
        if let Ok(pf) = File::open(&args[2]) {
            let mut cur_e: Option<usize> = None;
            let mut cur_g: Option<usize> = None;
            let mut raw_e: Vec<(usize, Vec<Seg>, Vec<Via>)> = Vec::new();
            let mut tmp_g: Vec<(Vec<Seg>, Vec<Via>)> = vec![(Vec::new(), Vec::new()); gnd_tap_edges.len()];
            for line in BufReader::new(pf).lines().flatten() {
                let t: Vec<&str> = line.split('\t').collect();
                if t.len() >= 2 && t[0] == "#E" {
                    let idx_e: usize = t[1].parse().unwrap_or(usize::MAX);
                    if t.len() >= 4 && idx_e < n_edges {
                        let ca: usize = t[2].parse().unwrap_or(all_edges[idx_e].1);
                        let cb: usize = t[3].parse().unwrap_or(all_edges[idx_e].2);
                        let nid0 = all_edges[idx_e].0;
                        if ca < ports_by_net[&nid0].len() && cb < ports_by_net[&nid0].len() {
                            all_edges[idx_e].1 = ca; all_edges[idx_e].2 = cb;
                        }
                    }
                    raw_e.push((idx_e, Vec::new(), Vec::new()));
                    cur_e = Some(raw_e.len() - 1);
                    cur_g = None;
                } else if t.len() >= 2 && t[0] == "#G" {
                    let idx_g: usize = t[1].parse().unwrap_or(usize::MAX);
                    cur_g = if idx_g < gnd_tap_edges.len() { Some(idx_g) } else { None };
                    cur_e = None;
                } else if t.len() >= 8 && t[0] == "SEG" {
                    if let Some(&nid) = name_to_nid.get(t[1]) {
                        let clr = nets[&nid].clearance;
                        let sg = Seg {
                            x1: (t[3].parse::<f64>().unwrap() * SCALE).round() as i32,
                            y1: (t[4].parse::<f64>().unwrap() * SCALE).round() as i32,
                            x2: (t[5].parse::<f64>().unwrap() * SCALE).round() as i32,
                            y2: (t[6].parse::<f64>().unwrap() * SCALE).round() as i32,
                            layer: t[2].parse().unwrap(),
                            net_id: nid,
                            width: t[7].parse().unwrap(),
                            clr,
                            fixed: false,
                            edge_idx: 0,
                        };
                        if let Some(ri) = cur_e { raw_e[ri].1.push(sg); }
                        else if let Some(gi) = cur_g { tmp_g[gi].0.push(sg); }
                    }
                } else if t.len() >= 6 && t[0] == "VIA" {
                    if let Some(&nid) = name_to_nid.get(t[1]) {
                        let clr = nets[&nid].clearance;
                        let vi = Via {
                            x: (t[2].parse::<f64>().unwrap() * SCALE).round() as i32,
                            y: (t[3].parse::<f64>().unwrap() * SCALE).round() as i32,
                            net_id: nid,
                            dia: t[4].parse().unwrap(),
                            drill: t[5].parse().unwrap(),
                            clr,
                            top_l: 0, bot_l: 4, fixed: false,
                            edge_idx: 0,
                        };
                        if let Some(ri) = cur_e { raw_e[ri].2.push(vi); }
                        else if let Some(gi) = cur_g { tmp_g[gi].1.push(vi); }
                    }
                }
            }
            // Match each loaded #E block by net_id + exact port endpoints (handles HashMap order & Steiner re-pairs 100% losslessly!)
            let mut tmp_e: Vec<(Vec<Seg>, Vec<Via>)> = vec![(Vec::new(), Vec::new()); n_edges];
            let mut claimed = vec![false; n_edges];
            let mut unplaced: Vec<(u32, Option<usize>, Option<usize>, Vec<Seg>, Vec<Via>)> = Vec::new();
            for (idx_e, sgs, vis) in raw_e {
                if sgs.is_empty() && vis.is_empty() { continue; }
                let nid = if !sgs.is_empty() { sgs[0].net_id } else { vis[0].net_id };
                let Some(pl) = ports_by_net.get(&nid) else { continue; };
                let end_a = if !sgs.is_empty() { (sgs[0].x1, sgs[0].y1, sgs[0].layer) } else { (vis[0].x, vis[0].y, 99) };
                let end_b = if !sgs.is_empty() { let ls = sgs[sgs.len()-1]; (ls.x2, ls.y2, ls.layer) } else { (vis[0].x, vis[0].y, 99) };
                let pa = pl.iter().position(|p| p.gx == end_a.0 && p.gy == end_a.1 && (end_a.2 == 99 || p.layer == end_a.2));
                let pb = pl.iter().position(|p| p.gx == end_b.0 && p.gy == end_b.1 && (end_b.2 == 99 || p.layer == end_b.2));
                // Check exact match first (including planetap ib.layer==99 where either pa or pb is ia!)
                let mut found: Option<usize> = None;
                if idx_e < n_edges && !claimed[idx_e] && all_edges[idx_e].0 == nid {
                    let (_, ea, eb, _) = all_edges[idx_e];
                    if (pl[eb].layer == 99 && (pa == Some(ea) || pb == Some(ea)))
                        || (pa == Some(ea) && pb == Some(eb)) || (pa == Some(eb) && pb == Some(ea)) {
                        found = Some(idx_e);
                    }
                }
                if found.is_none() {
                    for ei in 0..n_edges {
                        if claimed[ei] || all_edges[ei].0 != nid { continue; }
                        let (_, ea, eb, _) = all_edges[ei];
                        if (pl[eb].layer == 99 && (pa == Some(ea) || pb == Some(ea)))
                            || (pa == Some(ea) && pb == Some(eb)) || (pa == Some(eb) && pb == Some(ea)) {
                            found = Some(ei); break;
                        }
                    }
                }
                if let Some(ei) = found {
                    claimed[ei] = true;
                    tmp_e[ei] = (sgs, vis);
                } else {
                    unplaced.push((nid, pa, pb, sgs, vis));
                }
            }
            for (nid, pa, pb, sgs, vis) in unplaced {
                // Steiner-repaired multi-pin edge: assign to next unclaimed non-planetap edge of same net & update (ia, ib)!
                for ei in 0..n_edges {
                    if claimed[ei] || all_edges[ei].0 != nid { continue; }
                    let pl = &ports_by_net[&nid];
                    if pl[all_edges[ei].2].layer == 99 { continue; }
                    claimed[ei] = true;
                    if let (Some(a), Some(b)) = (pa, pb) {
                        if a != b {
                            let d = ((pl[a].gx - pl[b].gx) as f64).hypot((pl[a].gy - pl[b].gy) as f64);
                            all_edges[ei] = (nid, a, b, d);
                        }
                    }
                    tmp_e[ei] = (sgs, vis);
                    break;
                }
            }
            for (ei, (ref mut sgs, ref mut vis)) in tmp_e.iter_mut().enumerate() {
                for s in sgs.iter_mut() { s.edge_idx = ei; }
                for v in vis.iter_mut() { v.edge_idx = ei; }
            }
            for (gi, (ref mut sgs, ref mut vis)) in tmp_g.iter_mut().enumerate() {
                for s in sgs.iter_mut() { s.edge_idx = n_edges + gi; }
                for v in vis.iter_mut() { v.edge_idx = n_edges + gi; }
            }
            let mut loaded_ok = 0usize;
            for (ei, (sgs, vis)) in tmp_e.into_iter().enumerate() {
                if !sgs.is_empty() || !vis.is_empty() {
                    let sids: Vec<usize> = sgs.iter().map(|&s| grid.add_seg(s)).collect();
                    let vids: Vec<usize> = vis.iter().map(|&v| grid.add_via(v)).collect();
                    let (nid, ia, ib, _) = all_edges[ei];
                    let tmp = Some((sgs, vis, sids, vids));
                    if !edge_conflicts(&grid, &tmp, nid) {
                        edge_routes[ei] = tmp;
                        update_halo(&mut grid, &ports_by_net[&nid][ia], -1);
                        update_halo(&mut grid, &ports_by_net[&nid][ib], -1);
                        loaded_ok += 1;
                    } else if let Some((_, _, si, vi)) = tmp {
                        for s in si { grid.remove_seg(s); }
                        for v in vi { grid.remove_via(v); }
                    }
                }
            }
            for (gi, (sgs, vis)) in tmp_g.into_iter().enumerate() {
                if !sgs.is_empty() || !vis.is_empty() {
                    prev_gnd_loaded[gi] = Some((sgs, vis));
                }
            }
            let rem_l = n_edges - loaded_ok;
            conflict_cnt_init = Some(rem_l);
            eprintln!("FINISH warm-loaded {}/{} clean edges (closing {} remaining + pocket bridges on 96 cores!)", loaded_ok, n_edges, rem_l);
        }
    }
    if conflict_cnt_init.is_none() {
    let mut pass0_ok = 0usize;
    for ei in 0..n_edges {
        let (nid, ia, ib, _) = all_edges[ei];
        let net = &nets[&nid];
        let plist = &ports_by_net[&nid];
        if ei % 15 == 0 { h2d_cache.clear(); }
        stamp_id += 8;
        let max_exp = 450_000;
        let res = route_edge(&grid, net, &plist[ia], &plist[ib], false, 0, max_exp, ei, &mut g_score, &mut parent, &mut seen, stamp_id, &mut h2d_cache, false);
        if let Some((segs, vias)) = res {
            let sids: Vec<usize> = segs.iter().map(|&s| grid.add_seg(s)).collect();
            let vids: Vec<usize> = vias.iter().map(|&v| grid.add_via(v)).collect();
            edge_routes[ei] = Some((segs, vias, sids, vids));
            update_halo(&mut grid, &plist[ia], -1);
            update_halo(&mut grid, &plist[ib], -1);
            pass0_ok += 1;
        }
    }
    eprintln!("Pass 0 ({:.1}s): routed={}/{}", t_pf.elapsed().as_secs_f64(), pass0_ok, n_edges);

    // ── Phase 1.5: Asynchronous Negotiated PathFinder (ASYNCH-PF, 65s cap) ──
    {
        let t_gpf = std::time::Instant::now();
        h2d_cache.clear();
        // Seed remaining non-RF edges onto the grid one-by-one with gentle initial present-sharing cost (McMurchie-Ebeling PF)
        let seed_list: Vec<usize> = (0..n_edges).filter(|&ei| edge_routes[ei].is_none() && !nets[&all_edges[ei].0].is_rf).collect();
        for &ei in &seed_list {
            let (nid, ia, ib, _) = all_edges[ei];
            let net = &nets[&nid];
            let plist = &ports_by_net[&nid];
            stamp_id += 8;
            if let Some((segs, vias)) = route_edge(&grid, net, &plist[ia], &plist[ib], true, 45, 120_000, ei, &mut g_score, &mut parent, &mut seen, stamp_id, &mut h2d_cache, false)
                .or_else(|| { stamp_id += 8; route_edge(&grid, net, &plist[ib], &plist[ia], true, 45, 120_000, ei, &mut g_score, &mut parent, &mut seen, stamp_id, &mut h2d_cache, false) }) {
                let sids: Vec<usize> = segs.iter().map(|&s| grid.add_seg(s)).collect();
                let vids: Vec<usize> = vias.iter().map(|&v| grid.add_via(v)).collect();
                edge_routes[ei] = Some((segs, vias, sids, vids));
                update_halo(&mut grid, &plist[ia], -1);
                update_halo(&mut grid, &plist[ib], -1);
            }
        }
        let mut best_confl = usize::MAX;
        let mut best_snap: Option<Vec<Option<(Vec<Seg>, Vec<Via>)>>> = None;
        let gpf_secs: f64 = env::var("CHARM_GPF_SECS").ok().and_then(|v| v.parse().ok()).unwrap_or(260.0);
        for pf_it in 1..=140usize {
            if t_gpf.elapsed().as_secs_f64() > gpf_secs { break; }
            let mut confl: Vec<usize> = (0..n_edges).filter(|&ei| !nets[&all_edges[ei].0].is_rf && (edge_routes[ei].is_none() || edge_conflicts(&grid, &edge_routes[ei], all_edges[ei].0))).collect();
            if confl.is_empty() {
                eprintln!("Asynch PF converged in {} iters ({:.1}s): 0 conflicts!", pf_it - 1, t_gpf.elapsed().as_secs_f64());
                best_snap = None;
                break;
            }
            if confl.len() > 1 {
                let rot = (pf_it * 7) % confl.len();
                confl.rotate_left(rot);
            }
            // Dynamic Steiner MST chord retargeting: re-point conflicting multi-pin edges to shortest component-bridging pair!
            if pf_it >= 6 && pf_it % 4 == 0 {
                for &ei in &confl {
                    let (nid, ia, ib, _) = all_edges[ei];
                    let plist = &ports_by_net[&nid];
                    let np = plist.len();
                    if plist[ib].layer == 99 || np <= 2 { continue; }
                    let mut uf: Vec<usize> = (0..np).collect();
                    fn uff2(uf: &mut [usize], mut x: usize) -> usize {
                        while uf[x] != x { uf[x] = uf[uf[x]]; x = uf[x]; }
                        x
                    }
                    for (oei, &(onid, oa, ob, _)) in all_edges.iter().enumerate() {
                        if oei != ei && onid == nid && edge_routes[oei].is_some() && plist[ob].layer != 99 {
                            let ra = uff2(&mut uf, oa);
                            let rb = uff2(&mut uf, ob);
                            if ra != rb { uf[rb] = ra; }
                        }
                    }
                    let ra = uff2(&mut uf, ia);
                    let rb = uff2(&mut uf, ib);
                    if ra == rb { continue; }
                    let mut best = ((plist[ia].gx - plist[ib].gx).pow(2) + (plist[ia].gy - plist[ib].gy).pow(2), ia, ib);
                    for a in 0..np {
                        if plist[a].layer == 99 || uff2(&mut uf, a) != ra { continue; }
                        for b in 0..np {
                            if plist[b].layer == 99 || uff2(&mut uf, b) != rb { continue; }
                            let d2 = (plist[a].gx - plist[b].gx).pow(2) + (plist[a].gy - plist[b].gy).pow(2);
                            if d2 < best.0 { best = (d2, a, b); }
                        }
                    }
                    if (best.1, best.2) != (ia, ib) {
                        if edge_routes[ei].is_none() {
                            update_halo(&mut grid, &plist[ia], -1);
                            update_halo(&mut grid, &plist[ib], -1);
                            update_halo(&mut grid, &plist[best.1], 1);
                            update_halo(&mut grid, &plist[best.2], 1);
                        }
                        all_edges[ei] = (nid, best.1, best.2, (best.0 as f64).sqrt());
                    }
                }
            }
            // True occupancy-weighted McMurchie-Ebeling PathFinder with w=1.45 A*:
            // fast early iters (38 -> 150) spread 3+ pileups onto In2/In3/B.Cu; surgical h_fac clears every QFN/DSBGA pin cage!
            let pres_pf = ((28.0_f64 * 1.115_f64.powi(pf_it as i32)).round() as i32).min(9600);
            let hist_inc: u16 = if pf_it <= 12 { 10 } else if pf_it <= 26 { 18 } else if pf_it <= 44 { 32 } else { 52 };
            let pf_exp = if confl.len() <= 20 { 650_000 } else if confl.len() <= 60 { 320_000 } else if confl.len() <= 140 { 160_000 } else { 95_000 };
            for &ei in &confl {
                if t_gpf.elapsed().as_secs_f64() > gpf_secs { break; }
                // Skip if an earlier re-route in this round already resolved ei's conflicts!
                if edge_routes[ei].is_some() && !edge_conflicts(&grid, &edge_routes[ei], all_edges[ei].0) {
                    continue;
                }
                if let Some((ref segs, ref vias, _, _)) = edge_routes[ei] {
                    let nid = all_edges[ei].0;
                    for sg in segs {
                        if !grid.seg_all_conflicts(sg).is_empty() {
                            let steps = (sg.x2 - sg.x1).abs().max((sg.y2 - sg.y1).abs()).max(1);
                            let shw = sg.width * 0.5;
                            for k in 0..=steps {
                                let gx = sg.x1 + (sg.x2 - sg.x1) * k / steps;
                                let gy = sg.y1 + (sg.y2 - sg.y1) * k / steps;
                                if !grid.has_step_conflict(sg.layer, gx, gy, gx, gy, nid, shw, sg.clr) { continue; }
                                let nn = idx(sg.layer, gx, gy);
                                grid.hist[nn] = grid.hist[nn].saturating_add(hist_inc);
                                let h_half = (hist_inc / 2).max(1);
                                for &(dx_h, dy_h) in &[(-1i32, 0), (1, 0), (0, -1), (0, 1)] {
                                    let hx = gx + dx_h; let hy = gy + dy_h;
                                    if hx >= 0 && hx < NX as i32 && hy >= 0 && hy < NY as i32 {
                                        let hn = idx(sg.layer, hx, hy);
                                        grid.hist[hn] = grid.hist[hn].saturating_add(h_half);
                                    }
                                }
                            }
                        }
                    }
                    for v in vias {
                        if !grid.via_step_clear(v.x, v.y, nid, v.dia, v.drill, v.clr).is_empty() {
                            let h_rad = (hist_inc / 2).max(1);
                            for dy_h in -3i32..=3 {
                                for dx_h in -3i32..=3 {
                                    let d2 = dx_h * dx_h + dy_h * dy_h;
                                    if d2 > 10 { continue; }
                                    let hx = v.x + dx_h; let hy = v.y + dy_h;
                                    if hx < 0 || hx >= NX as i32 || hy < 0 || hy >= NY as i32 { continue; }
                                    let inc_v = if d2 <= 2 { hist_inc } else { h_rad };
                                    for l in 0..NL {
                                        // In4.Cu (3) allowed outside RF/USB keepout masks
                                        let hn = idx(l, hx, hy);
                                        grid.hist[hn] = grid.hist[hn].saturating_add(inc_v);
                                    }
                                    if d2 <= 5 {
                                        let hxy = xy_idx(hx, hy);
                                        grid.via_hist[hxy] = grid.via_hist[hxy].saturating_add(if d2 == 0 { 2 } else { 1 });
                                    }
                                }
                            }
                        }
                    }
                }
                let mut old_route: Option<(Vec<Seg>, Vec<Via>)> = None;
                if let Some((os, ov, sids, vids)) = edge_routes[ei].take() {
                    for si in sids { grid.remove_seg(si); }
                    for vi in vids { grid.remove_via(vi); }
                    let (nid, ia, ib, _) = all_edges[ei];
                    update_halo(&mut grid, &ports_by_net[&nid][ia], 1);
                    update_halo(&mut grid, &ports_by_net[&nid][ib], 1);
                    old_route = Some((os, ov));
                }
                let (nid, ia, ib, _) = all_edges[ei];
                let net = &nets[&nid];
                let plist = &ports_by_net[&nid];
                let (pa, pb) = if (pf_it & 1) == 0 { (&plist[ia], &plist[ib]) } else { (&plist[ib], &plist[ia]) };
                stamp_id += 8;
                let clean_try = if pf_it >= 35 {
                    route_edge(&grid, net, pa, pb, false, 0, pf_exp, ei, &mut g_score, &mut parent, &mut seen, stamp_id, &mut h2d_cache, false)
                } else { None };
                if let Some((segs, vias)) = clean_try
                    .or_else(|| { stamp_id += 8; route_edge(&grid, net, pa, pb, true, pres_pf, pf_exp, ei, &mut g_score, &mut parent, &mut seen, stamp_id, &mut h2d_cache, false) })
                    .or_else(|| { stamp_id += 8; route_edge(&grid, net, pb, pa, true, pres_pf, pf_exp, ei, &mut g_score, &mut parent, &mut seen, stamp_id, &mut h2d_cache, false) })
                    .or_else(|| { if pres_pf > 600 { stamp_id += 8; route_edge(&grid, net, pa, pb, true, (pres_pf / 4).max(220), pf_exp, ei, &mut g_score, &mut parent, &mut seen, stamp_id, &mut h2d_cache, true) } else { None } }) {
                    let sids: Vec<usize> = segs.iter().map(|&s| grid.add_seg(s)).collect();
                    let vids: Vec<usize> = vias.iter().map(|&v| grid.add_via(v)).collect();
                    edge_routes[ei] = Some((segs, vias, sids, vids));
                    update_halo(&mut grid, &plist[ia], -1);
                    update_halo(&mut grid, &plist[ib], -1);
                } else if let Some((os, ov)) = old_route {
                    let sids: Vec<usize> = os.iter().map(|&s| grid.add_seg(s)).collect();
                    let vids: Vec<usize> = ov.iter().map(|&v| grid.add_via(v)).collect();
                    edge_routes[ei] = Some((os, ov, sids, vids));
                    update_halo(&mut grid, &plist[ia], -1);
                    update_halo(&mut grid, &plist[ib], -1);
                }
            }
            let cur_c = (0..n_edges).filter(|&ei| edge_routes[ei].is_none() || edge_conflicts(&grid, &edge_routes[ei], all_edges[ei].0)).count();
            eprintln!("Asynch PF iter {} ({:.1}s): confl={}/{}", pf_it, t_gpf.elapsed().as_secs_f64(), cur_c, n_edges);
            if cur_c < best_confl {
                best_confl = cur_c;
                best_snap = Some(edge_routes.iter().map(|opt| opt.as_ref().map(|(s, v, _, _)| (s.clone(), v.clone()))).collect());
            }
        }
        if let Some(snap) = best_snap {
            for ei in 0..n_edges {
                if let Some((_, _, sids, vids)) = edge_routes[ei].take() {
                    for si in sids { grid.remove_seg(si); }
                    for vi in vids { grid.remove_via(vi); }
                    let (nid, ia, ib, _) = all_edges[ei];
                    update_halo(&mut grid, &ports_by_net[&nid][ia], 1);
                    update_halo(&mut grid, &ports_by_net[&nid][ib], 1);
                }
            }
            for (ei, opt) in snap.into_iter().enumerate() {
                if let Some((s, v)) = opt {
                    let sids: Vec<usize> = s.iter().map(|&sg| grid.add_seg(sg)).collect();
                    let vids: Vec<usize> = v.iter().map(|&vi| grid.add_via(vi)).collect();
                    edge_routes[ei] = Some((s, v, sids, vids));
                    let (nid, ia, ib, _) = all_edges[ei];
                    update_halo(&mut grid, &ports_by_net[&nid][ia], -1);
                    update_halo(&mut grid, &ports_by_net[&nid][ib], -1);
                }
            }
        }
        // Clean eviction: remove conflicting edges one by one (worst conflict first) until 0 overlaps remain!
        loop {
            let mut worst_ei: Option<(usize, usize)> = None;
            for ei in 0..n_edges {
                if let Some((ref segs, ref vias, _, _)) = edge_routes[ei] {
                    let nid = all_edges[ei].0;
                    let mut c_cnt = 0usize;
                    for sg in segs { c_cnt += grid.seg_all_conflicts(sg).len(); }
                    for v in vias { c_cnt += grid.via_step_clear(v.x, v.y, nid, v.dia, v.drill, v.clr).len(); }
                    if c_cnt > 0 && worst_ei.map_or(true, |(_, bc)| c_cnt > bc) {
                        worst_ei = Some((ei, c_cnt));
                    }
                }
            }
            let Some((wei, _)) = worst_ei else { break; };
            if let Some((_, _, sids, vids)) = edge_routes[wei].take() {
                for si in sids { grid.remove_seg(si); }
                for vi in vids { grid.remove_via(vi); }
                let (nid, ia, ib, _) = all_edges[wei];
                update_halo(&mut grid, &ports_by_net[&nid][ia], 1);
                update_halo(&mut grid, &ports_by_net[&nid][ib], 1);
            }
        }
        let pf_clean = edge_routes.iter().filter(|x| x.is_some()).count();
        eprintln!("After Global PF clean ({:.1}s): routed={}/{}", t_gpf.elapsed().as_secs_f64(), pf_clean, n_edges);
        let _ = seed_list;
    }

    // ── Phase 2: Quick TRR (rip <= 24 blockers cleanly, 35s cap) ──
    let t_trr1 = std::time::Instant::now();
    h2d_cache.clear();
    for _trr_round in 0..5 {
        if t_trr1.elapsed().as_secs_f64() > 50.0 { break; }
        let mut missing: Vec<usize> = (0..n_edges).filter(|&ei| edge_routes[ei].is_none() && !nets[&all_edges[ei].0].is_rf).collect();
        if missing.is_empty() { break; }
        missing.sort_by_key(|&ei| {
            let (nid, ia, ib, _) = all_edges[ei];
            let pl = &ports_by_net[&nid];
            (pl[ia].gx - pl[ib].gx).abs() + (pl[ia].gy - pl[ib].gy).abs()
        });
        let mut gained = 0usize;
        for &ei in &missing {
            if t_trr1.elapsed().as_secs_f64() > 50.0 { break; }
            let (nid, ia, ib, _) = all_edges[ei];
            let net = &nets[&nid];
            let plist = &ports_by_net[&nid];
            stamp_id += 8;
            if let Some((segs, vias)) = route_edge(&grid, net, &plist[ia], &plist[ib], false, 0, 140_000, ei, &mut g_score, &mut parent, &mut seen, stamp_id, &mut h2d_cache, false)
                .or_else(|| { stamp_id += 8; route_edge(&grid, net, &plist[ib], &plist[ia], false, 0, 140_000, ei, &mut g_score, &mut parent, &mut seen, stamp_id, &mut h2d_cache, false) }) {
                let sids: Vec<usize> = segs.iter().map(|&s| grid.add_seg(s)).collect();
                let vids: Vec<usize> = vias.iter().map(|&v| grid.add_via(v)).collect();
                edge_routes[ei] = Some((segs, vias, sids, vids));
                update_halo(&mut grid, &plist[ia], -1);
                update_halo(&mut grid, &plist[ib], -1);
                gained += 1;
                continue;
            }
            // Trial congested route to find exact blockers (<= 20)
            stamp_id += 8;
            let Some((t_segs, t_vias)) = route_edge(&grid, net, &plist[ia], &plist[ib], true, 4200, 380_000, ei, &mut g_score, &mut parent, &mut seen, stamp_id, &mut h2d_cache, false)
                .or_else(|| { stamp_id += 8; route_edge(&grid, net, &plist[ib], &plist[ia], true, 4200, 380_000, ei, &mut g_score, &mut parent, &mut seen, stamp_id, &mut h2d_cache, false) }) else { continue; };
            let mut bset: Vec<usize> = Vec::new();
            let mut hit_fixed = false;
            for sg in &t_segs {
                for c in grid.seg_all_conflicts(sg) {
                    if c == usize::MAX { hit_fixed = true; break; }
                    if !bset.contains(&c) { bset.push(c); }
                }
                if hit_fixed { break; }
            }
            for v in &t_vias {
                for c in grid.via_step_clear(v.x, v.y, nid, v.dia, v.drill, v.clr) {
                    if c == usize::MAX { hit_fixed = true; break; }
                    if !bset.contains(&c) { bset.push(c); }
                }
                if hit_fixed { break; }
            }
            if hit_fixed || bset.is_empty() || bset.len() > 32 || bset.iter().any(|&bi| nets[&all_edges[bi].0].is_rf) { continue; }
            // Rip blockers, route ei cleanly, then re-route blockers cleanly
            let mut saved_b = Vec::new();
            for &bi in &bset {
                if let Some((bs, bv, bsids, bvids)) = edge_routes[bi].take() {
                    for si in bsids { grid.remove_seg(si); }
                    for vi in bvids { grid.remove_via(vi); }
                    let (bnid, bia, bib, _) = all_edges[bi];
                    update_halo(&mut grid, &ports_by_net[&bnid][bia], 1);
                    update_halo(&mut grid, &ports_by_net[&bnid][bib], 1);
                    saved_b.push((bi, bs, bv));
                }
            }
            stamp_id += 8;
            let mut all_ok = false;
            if let Some((es, ev)) = route_edge(&grid, net, &plist[ia], &plist[ib], false, 0, 160_000, ei, &mut g_score, &mut parent, &mut seen, stamp_id, &mut h2d_cache, false).or_else(|| { stamp_id += 8; route_edge(&grid, net, &plist[ib], &plist[ia], false, 0, 160_000, ei, &mut g_score, &mut parent, &mut seen, stamp_id, &mut h2d_cache, false) }) {
                let esids: Vec<usize> = es.iter().map(|&s| grid.add_seg(s)).collect();
                let evids: Vec<usize> = ev.iter().map(|&v| grid.add_via(v)).collect();
                edge_routes[ei] = Some((es, ev, esids, evids));
                update_halo(&mut grid, &plist[ia], -1);
                update_halo(&mut grid, &plist[ib], -1);
                let mut b_ok = true;
                let mut placed_b = Vec::new();
                for &(bi, _, _) in &saved_b {
                    let (bnid, bia, bib, _) = all_edges[bi];
                    let bnet = &nets[&bnid];
                    let bpl = &ports_by_net[&bnid];
                    stamp_id += 8;
                    if let Some((ns, nv)) = route_edge(&grid, bnet, &bpl[bia], &bpl[bib], false, 0, 160_000, bi, &mut g_score, &mut parent, &mut seen, stamp_id, &mut h2d_cache, false).or_else(|| { stamp_id += 8; route_edge(&grid, bnet, &bpl[bib], &bpl[bia], false, 0, 160_000, bi, &mut g_score, &mut parent, &mut seen, stamp_id, &mut h2d_cache, false) }) {
                        let nsids: Vec<usize> = ns.iter().map(|&s| grid.add_seg(s)).collect();
                        let nvids: Vec<usize> = nv.iter().map(|&v| grid.add_via(v)).collect();
                        edge_routes[bi] = Some((ns, nv, nsids, nvids));
                        update_halo(&mut grid, &bpl[bia], -1);
                        update_halo(&mut grid, &bpl[bib], -1);
                        placed_b.push(bi);
                    } else {
                        b_ok = false;
                        break;
                    }
                }
                if b_ok {
                    all_ok = true;
                    gained += 1;
                } else {
                    for bi in placed_b {
                        if let Some((_, _, bsids, bvids)) = edge_routes[bi].take() {
                            for si in bsids { grid.remove_seg(si); }
                            for vi in bvids { grid.remove_via(vi); }
                            let (bnid, bia, bib, _) = all_edges[bi];
                            update_halo(&mut grid, &ports_by_net[&bnid][bia], 1);
                            update_halo(&mut grid, &ports_by_net[&bnid][bib], 1);
                        }
                    }
                    if let Some((_, _, esids, evids)) = edge_routes[ei].take() {
                        for si in esids { grid.remove_seg(si); }
                        for vi in evids { grid.remove_via(vi); }
                        update_halo(&mut grid, &plist[ia], 1);
                        update_halo(&mut grid, &plist[ib], 1);
                    }
                }
            }
            if !all_ok {
                for (bi, bs, bv) in saved_b {
                    let (bnid, bia, bib, _) = all_edges[bi];
                    let bsids: Vec<usize> = bs.iter().map(|&s| grid.add_seg(s)).collect();
                    let bvids: Vec<usize> = bv.iter().map(|&v| grid.add_via(v)).collect();
                    edge_routes[bi] = Some((bs, bv, bsids, bvids));
                    update_halo(&mut grid, &ports_by_net[&bnid][bia], -1);
                    update_halo(&mut grid, &ports_by_net[&bnid][bib], -1);
                }
            }
        }
        let cur_ok = (0..n_edges).filter(|&ei| edge_routes[ei].is_some()).count();
        eprintln!("TRR round {}: +{gained} -> {}/{}", _trr_round + 1, cur_ok, n_edges);
        if gained == 0 { break; }
    }



    let t_pre = std::time::Instant::now();
    for ei in 0..all_edges.len() {
        if edge_routes[ei].is_some() { continue; }
        let (nid, ia, ib, _) = all_edges[ei];
        let net = &nets[&nid];
        let plist = &ports_by_net[&nid];
        stamp_id += 8;
        let r_ok = route_edge(&grid, net, &plist[ia], &plist[ib], false, 0, 600_000, ei, &mut g_score, &mut parent, &mut seen, stamp_id, &mut h2d_cache, true)
            .or_else(|| { stamp_id += 8; route_edge(&grid, net, &plist[ib], &plist[ia], false, 0, 600_000, ei, &mut g_score, &mut parent, &mut seen, stamp_id, &mut h2d_cache, true) });
        if let Some((segs, vias)) = r_ok {
            let sids: Vec<usize> = segs.iter().map(|&s| grid.add_seg(s)).collect();
            let vids: Vec<usize> = vias.iter().map(|&v| grid.add_via(v)).collect();
            edge_routes[ei] = Some((segs, vias, sids, vids));
        }
    }
    let clean_pf = edge_routes.iter().filter(|x| x.is_some()).count();
    let mut conflict_cnt = all_edges.len() - clean_pf;
    eprintln!("After Pre-sweep ({:.1}s): routed={}/{} remaining={}", t_pre.elapsed().as_secs_f64(), clean_pf, all_edges.len(), conflict_cnt);

    // ── Pass 2: Local Monotone PathFinder (LMPF) — 100% monotone cluster convergence! ──
    if conflict_cnt > 0 {
        h2d_cache.clear();
        let t_pol = std::time::Instant::now();
        // Sort unrouted edges shortest Manhattan first so easy/short ones clear before long cross-board edges!
        let mut rem_list: Vec<usize> = (0..all_edges.len()).filter(|&ei| edge_routes[ei].is_none()).collect();
        rem_list.sort_by_key(|&ei| {
            let (nid, ia, ib, _) = all_edges[ei];
            let pl = &ports_by_net[&nid];
            (pl[ia].gx - pl[ib].gx).abs() + (pl[ia].gy - pl[ib].gy).abs()
        });
        let mut pol_q: std::collections::VecDeque<usize> = rem_list.into_iter().collect();
        let mut pol_fc = vec![0usize; all_edges.len()];

        while let Some(ei) = pol_q.pop_front() {
            if t_pol.elapsed().as_secs_f64() > 35.0 { break; }
            if edge_routes[ei].is_some() { continue; }
            let (nid, ia, ib, _) = all_edges[ei];
            let net = &nets[&nid];
            let plist = &ports_by_net[&nid];

            // 1) Try direct clean route first
            stamp_id += 8;
            let (pa, pb) = if (pol_fc[ei] & 1) == 0 { (&plist[ia], &plist[ib]) } else { (&plist[ib], &plist[ia]) };
            if let Some((segs, vias)) = route_edge(&grid, net, pa, pb, false, 0, 140_000, ei, &mut g_score, &mut parent, &mut seen, stamp_id, &mut h2d_cache, true) {
                let sids: Vec<usize> = segs.iter().map(|&s| grid.add_seg(s)).collect();
                let vids: Vec<usize> = vias.iter().map(|&v| grid.add_via(v)).collect();
                edge_routes[ei] = Some((segs, vias, sids, vids));
                eprintln!("  LMPF_DIRECT +1: {}", net.name);
                continue;
            }

            // 2) Trial route with HIGH congestion penalty (min-blocker-count!) to seed a tiny 1..5-blocker cluster!
            let pres0 = match pol_fc[ei] { 0 => 4800, 1 => 1800, _ => 650 };
            stamp_id += 8;
            let c_res = route_edge(&grid, net, pa, pb, true, pres0, 650_000, ei, &mut g_score, &mut parent, &mut seen, stamp_id, &mut h2d_cache, pol_fc[ei] >= 1)
                .or_else(|| { stamp_id += 8; route_edge(&grid, net, pb, pa, true, pres0, 650_000, ei, &mut g_score, &mut parent, &mut seen, stamp_id, &mut h2d_cache, true) });
            let Some((c_segs, c_vias)) = c_res else {
                eprintln!("  LMPF_REJ ei={} {} reason=c_res_none", ei, net.name);
                pol_fc[ei] += 1;
                continue;
            };
            let mut bset: Vec<usize> = Vec::new();
            let mut hit_fixed = false;
            for sg in &c_segs { for cid in grid.seg_all_conflicts(sg) { if cid == usize::MAX { hit_fixed = true; break; } if !bset.contains(&cid) { bset.push(cid); } } if hit_fixed { break; } }
            if !hit_fixed {
                for v in &c_vias { for cid in grid.via_step_clear(v.x, v.y, nid, v.dia, v.drill, v.clr) { if cid == usize::MAX { hit_fixed = true; break; } if !bset.contains(&cid) { bset.push(cid); } } if hit_fixed { break; } }
            }
            if hit_fixed {
                eprintln!("  LMPF_REJ ei={} {} reason=hit_fixed bset={}", ei, net.name, bset.len());
                pol_fc[ei] += 1;
                if pol_fc[ei] < 2 { pol_q.push_back(ei); }
                continue;
            }

            if bset.is_empty() {
                let sids: Vec<usize> = c_segs.iter().map(|&s| grid.add_seg(s)).collect();
                let vids: Vec<usize> = c_vias.iter().map(|&v| grid.add_via(v)).collect();
                edge_routes[ei] = Some((c_segs, c_vias, sids, vids));
                eprintln!("  LMPF_DIRECT_C +1: {}", net.name);
                continue;
            }
            if bset.len() > 24 || bset.iter().any(|&bi| nets[&all_edges[bi].0].is_rf || edge_routes[bi].is_none()) {
                eprintln!("  LMPF_REJ ei={} {} reason=bset_cap({})", ei, net.name, bset.len());
                pol_fc[ei] += 1;
                if pol_fc[ei] < 3 { pol_q.push_back(ei); }
                continue;
            }

            // 3) Snapshot bset + run 6-iteration Local Negotiated PathFinder on cluster = [ei] + bset (+ max 4 extra blockers -> cap 14)!
            let mut saved: Vec<(usize, Option<(Vec<Seg>, Vec<Via>)>)> = Vec::new();
            let mut cluster: Vec<usize> = vec![ei];
            saved.push((ei, None));
            for &bi in &bset {
                if let Some((bs, bv, bsids, bvids)) = edge_routes[bi].take() {
                    for si in bsids { grid.remove_seg(si); }
                    for vi in bvids { grid.remove_via(vi); }
                    saved.push((bi, Some((bs, bv))));
                    cluster.push(bi);
                }
            }
            // Place ei on grid first (c_segs/c_vias was already clean against the outside world except bset which we just removed!)
            {
                let sids: Vec<usize> = c_segs.iter().map(|&s| grid.add_seg(s)).collect();
                let vids: Vec<usize> = c_vias.iter().map(|&v| grid.add_via(v)).collect();
                edge_routes[ei] = Some((c_segs, c_vias, sids, vids));
            }
            let mut local_hist: Vec<(usize, u16)> = Vec::new();
            let mut converged = false;
            for lpf_it in 1..=10usize {
                if t_pol.elapsed().as_secs_f64() > 145.0 { break; }
                let pres_l = 450i32 + (lpf_it as i32) * 380;
                // On it 1, route bset (skipping ei which is placed); on it >= 2, re-route ONLY missing or conflicting cluster edges!
                let mut to_route: Vec<usize> = Vec::new();
                if lpf_it == 1 {
                    for &ci in &cluster[1..] { to_route.push(ci); }
                } else {
                    for &ci in &cluster {
                        if edge_routes[ci].is_none() || edge_conflicts(&grid, &edge_routes[ci], all_edges[ci].0) {
                            to_route.push(ci);
                        }
                    }
                    // If stuck with a missing edge on it >= 5, also include ei so ei & blocker can swap channels!
                    if lpf_it >= 5 && !to_route.is_empty() && !to_route.contains(&ei) && cluster.iter().any(|&ci| edge_routes[ci].is_none()) {
                        to_route.push(ei);
                    }
                    if to_route.len() > 1 {
                        let rot = lpf_it % to_route.len();
                        to_route.rotate_left(rot);
                    }
                }
                if to_route.is_empty() { converged = true; break; }

                // Bump hist on current overlaps inside cluster
                for &ci in &to_route {
                    if let Some((ref segs, ref vias, _, _)) = edge_routes[ci] {
                        for sg in segs {
                            let steps = (sg.x2 - sg.x1).abs().max((sg.y2 - sg.y1).abs()).max(1);
                            for k in 0..=steps {
                                let gx = sg.x1 + (sg.x2 - sg.x1) * k / steps;
                                let gy = sg.y1 + (sg.y2 - sg.y1) * k / steps;
                                let nn = idx(sg.layer, gx, gy);
                                grid.hist[nn] = grid.hist[nn].saturating_add(160);
                                local_hist.push((nn, 160));
                            }
                        }
                        for v in vias {
                            for l in 0..NL {
                                let nn = idx(l, v.x, v.y);
                                grid.hist[nn] = grid.hist[nn].saturating_add(160);
                                local_hist.push((nn, 160));
                            }
                        }
                    }
                    if let Some((_, _, sids, vids)) = edge_routes[ci].take() {
                        for si in sids { grid.remove_seg(si); }
                        for vi in vids { grid.remove_via(vi); }
                    }
                }

                // Route each edge in to_route: try clean first, else allow_cong against cluster edges (absorbing up to cap 28 non-RF neighbors)!
                for &ci in &to_route {
                    let (cnid, cia, cib, _) = all_edges[ci];
                    let cnet = &nets[&cnid];
                    let cpl = &ports_by_net[&cnid];
                    let (cp0, cp1) = if (lpf_it & 1) == 0 { (&cpl[cia], &cpl[cib]) } else { (&cpl[cib], &cpl[cia]) };
                    stamp_id += 8;
                    if let Some((rs, rv)) = route_edge(&grid, cnet, cp0, cp1, false, 0, 180_000, ci, &mut g_score, &mut parent, &mut seen, stamp_id, &mut h2d_cache, lpf_it >= 4).or_else(|| { if lpf_it >= 3 { stamp_id += 8; route_edge(&grid, cnet, cp1, cp0, false, 0, 180_000, ci, &mut g_score, &mut parent, &mut seen, stamp_id, &mut h2d_cache, lpf_it >= 4) } else { None } }) {
                        let sids: Vec<usize> = rs.iter().map(|&s| grid.add_seg(s)).collect();
                        let vids: Vec<usize> = rv.iter().map(|&v| grid.add_via(v)).collect();
                        edge_routes[ci] = Some((rs, rv, sids, vids));
                        continue;
                    }
                    if lpf_it < 9 {
                        stamp_id += 8;
                        if let Some((rs, rv)) = route_edge(&grid, cnet, cp0, cp1, true, pres_l, 220_000, ci, &mut g_score, &mut parent, &mut seen, stamp_id, &mut h2d_cache, lpf_it >= 3) {
                            // Check any outside-cluster conflicts; absorb up to cluster len 28 if non-RF
                            let mut extra = Vec::new();
                            let mut bad_out = false;
                            for sg in &rs {
                                for cid in grid.seg_all_conflicts(sg) {
                                    if cid == usize::MAX { bad_out = true; break; }
                                    if !cluster.contains(&cid) {
                                        if nets[&all_edges[cid].0].is_rf || edge_routes[cid].is_none() || cluster.len() + extra.len() >= 28 {
                                            bad_out = true; break;
                                        }
                                        if !extra.contains(&cid) { extra.push(cid); }
                                    }
                                }
                                if bad_out { break; }
                            }
                            if !bad_out {
                                for v in &rv {
                                    for cid in grid.via_step_clear(v.x, v.y, cnid, v.dia, v.drill, v.clr) {
                                        if cid == usize::MAX { bad_out = true; break; }
                                        if !cluster.contains(&cid) {
                                            if nets[&all_edges[cid].0].is_rf || edge_routes[cid].is_none() || cluster.len() + extra.len() >= 28 {
                                                bad_out = true; break;
                                            }
                                            if !extra.contains(&cid) { extra.push(cid); }
                                        }
                                    }
                                    if bad_out { break; }
                                }
                            }
                            if !bad_out {
                                for ebi in extra {
                                    if let Some((ebs, ebv, esids, evids)) = edge_routes[ebi].take() {
                                        for si in esids { grid.remove_seg(si); }
                                        for vi in evids { grid.remove_via(vi); }
                                        saved.push((ebi, Some((ebs, ebv))));
                                        cluster.push(ebi);
                                    }
                                }
                                let sids: Vec<usize> = rs.iter().map(|&s| grid.add_seg(s)).collect();
                                let vids: Vec<usize> = rv.iter().map(|&v| grid.add_via(v)).collect();
                                edge_routes[ci] = Some((rs, rv, sids, vids));
                            }
                        }
                    }
                }
                if cluster.iter().all(|&ci| edge_routes[ci].is_some() && !edge_conflicts(&grid, &edge_routes[ci], all_edges[ci].0)) {
                    converged = true;
                    break;
                }
            }

            if converged {
                eprintln!("  LMPF_GAIN +1: {} (cluster={} converged)", net.name, cluster.len());
                for x in pol_fc.iter_mut() { *x = (*x).saturating_sub(1); }
            } else {
                // Undo temporary local_hist & restore exact saved snapshot (0 regressions!)
                for (nn, delta) in local_hist {
                    grid.hist[nn] = grid.hist[nn].saturating_sub(delta);
                }
                for &(ci, _) in &saved {
                    if let Some((_, _, sids, vids)) = edge_routes[ci].take() {
                        for si in sids { grid.remove_seg(si); }
                        for vi in vids { grid.remove_via(vi); }
                    }
                }
                for (ci, maybe_r) in saved {
                    if let Some((bs, bv)) = maybe_r {
                        let sids: Vec<usize> = bs.iter().map(|&s| grid.add_seg(s)).collect();
                        let vids: Vec<usize> = bv.iter().map(|&v| grid.add_via(v)).collect();
                        edge_routes[ci] = Some((bs, bv, sids, vids));
                    }
                }
                eprintln!("  LMPF_REJ ei={} {} reason=lpf_fail(cluster={})", ei, net.name, cluster.len());
                pol_fc[ei] += 1;
                if pol_fc[ei] < 3 { pol_q.push_back(ei); }
            }
        }
        let r_pol = edge_routes.iter().filter(|x| x.is_some()).count();
        eprintln!("After polish ({:.1}s): routed={}/{} remaining={}", t_pol.elapsed().as_secs_f64(), r_pol, all_edges.len(), all_edges.len() - r_pol);
        conflict_cnt = all_edges.len() - r_pol;
    }

    // Post-LMPF TRR rescue pass (<= 20 blockers, 30s time cap) on any remaining edges unblocked by LMPF
    if conflict_cnt > 0 {
        h2d_cache.clear();
        let t_trr2 = std::time::Instant::now();
        for _trr2 in 0..5 {
            if t_trr2.elapsed().as_secs_f64() > 40.0 { break; }
            let missing: Vec<usize> = (0..n_edges).filter(|&ei| edge_routes[ei].is_none() && !nets[&all_edges[ei].0].is_rf).collect();
            if missing.is_empty() { break; }
            let mut gained = 0usize;
            for &ei in &missing {
                if t_trr2.elapsed().as_secs_f64() > 40.0 { break; }
                let (nid, ia, ib, _) = all_edges[ei];
                let net = &nets[&nid];
                let plist = &ports_by_net[&nid];
                stamp_id += 8;
                if let Some((segs, vias)) = route_edge(&grid, net, &plist[ia], &plist[ib], false, 0, 450_000, ei, &mut g_score, &mut parent, &mut seen, stamp_id, &mut h2d_cache, false)
                    .or_else(|| { stamp_id += 8; route_edge(&grid, net, &plist[ib], &plist[ia], false, 0, 450_000, ei, &mut g_score, &mut parent, &mut seen, stamp_id, &mut h2d_cache, false) }) {
                    let sids: Vec<usize> = segs.iter().map(|&s| grid.add_seg(s)).collect();
                    let vids: Vec<usize> = vias.iter().map(|&v| grid.add_via(v)).collect();
                    edge_routes[ei] = Some((segs, vias, sids, vids));
                    gained += 1;
                    continue;
                }
                stamp_id += 8;
                let Some((t_segs, t_vias)) = route_edge(&grid, net, &plist[ia], &plist[ib], true, 4200, 600_000, ei, &mut g_score, &mut parent, &mut seen, stamp_id, &mut h2d_cache, false)
                    .or_else(|| { stamp_id += 8; route_edge(&grid, net, &plist[ib], &plist[ia], true, 4200, 600_000, ei, &mut g_score, &mut parent, &mut seen, stamp_id, &mut h2d_cache, false) }) else { continue; };
                let mut bset: Vec<usize> = Vec::new();
                let mut hit_fixed = false;
                for sg in &t_segs {
                    for c in grid.seg_all_conflicts(sg) {
                        if c == usize::MAX { hit_fixed = true; break; }
                        if !bset.contains(&c) { bset.push(c); }
                    }
                    if hit_fixed { break; }
                }
                for v in &t_vias {
                    for c in grid.via_step_clear(v.x, v.y, nid, v.dia, v.drill, v.clr) {
                        if c == usize::MAX { hit_fixed = true; break; }
                        if !bset.contains(&c) { bset.push(c); }
                    }
                    if hit_fixed { break; }
                }
                if hit_fixed || bset.is_empty() || bset.len() > 32 || bset.iter().any(|&bi| nets[&all_edges[bi].0].is_rf) { continue; }
                let mut saved_b = Vec::new();
                for &bi in &bset {
                    if let Some((bs, bv, bsids, bvids)) = edge_routes[bi].take() {
                        for si in bsids { grid.remove_seg(si); }
                        for vi in bvids { grid.remove_via(vi); }
                        saved_b.push((bi, bs, bv));
                    }
                }
                stamp_id += 8;
                let mut all_ok = false;
                if let Some((es, ev)) = route_edge(&grid, net, &plist[ia], &plist[ib], false, 0, 220_000, ei, &mut g_score, &mut parent, &mut seen, stamp_id, &mut h2d_cache, false)
                    .or_else(|| { stamp_id += 8; route_edge(&grid, net, &plist[ib], &plist[ia], false, 0, 220_000, ei, &mut g_score, &mut parent, &mut seen, stamp_id, &mut h2d_cache, false) }) {
                    let esids: Vec<usize> = es.iter().map(|&s| grid.add_seg(s)).collect();
                    let evids: Vec<usize> = ev.iter().map(|&v| grid.add_via(v)).collect();
                    edge_routes[ei] = Some((es, ev, esids, evids));
                    let mut b_ok = true;
                    let mut placed_b = Vec::new();
                    for &(bi, _, _) in &saved_b {
                        let (bnid, bia, bib, _) = all_edges[bi];
                        let bnet = &nets[&bnid];
                        let bpl = &ports_by_net[&bnid];
                        stamp_id += 8;
                        if let Some((ns, nv)) = route_edge(&grid, bnet, &bpl[bia], &bpl[bib], false, 0, 220_000, bi, &mut g_score, &mut parent, &mut seen, stamp_id, &mut h2d_cache, false)
                            .or_else(|| { stamp_id += 8; route_edge(&grid, bnet, &bpl[bib], &bpl[bia], false, 0, 220_000, bi, &mut g_score, &mut parent, &mut seen, stamp_id, &mut h2d_cache, false) }) {
                            let nsids: Vec<usize> = ns.iter().map(|&s| grid.add_seg(s)).collect();
                            let nvids: Vec<usize> = nv.iter().map(|&v| grid.add_via(v)).collect();
                            edge_routes[bi] = Some((ns, nv, nsids, nvids));
                            placed_b.push(bi);
                        } else {
                            b_ok = false;
                            break;
                        }
                    }
                    if b_ok {
                        all_ok = true;
                        gained += 1;
                    } else {
                        for bi in placed_b {
                            if let Some((_, _, bsids, bvids)) = edge_routes[bi].take() {
                                for si in bsids { grid.remove_seg(si); }
                                for vi in bvids { grid.remove_via(vi); }
                            }
                        }
                        if let Some((_, _, esids, evids)) = edge_routes[ei].take() {
                            for si in esids { grid.remove_seg(si); }
                            for vi in evids { grid.remove_via(vi); }
                        }
                    }
                }
                if !all_ok {
                    for (bi, bs, bv) in saved_b {
                        let bsids: Vec<usize> = bs.iter().map(|&s| grid.add_seg(s)).collect();
                        let bvids: Vec<usize> = bv.iter().map(|&v| grid.add_via(v)).collect();
                        edge_routes[bi] = Some((bs, bv, bsids, bvids));
                    }
                }
            }
            let cur_ok = (0..n_edges).filter(|&ei| edge_routes[ei].is_some()).count();
            eprintln!("Post-LMPF TRR {}: +{gained} -> {}/{}", _trr2 + 1, cur_ok, n_edges);
            if gained == 0 { break; }
        }
    }
    }
    let mut conflict_cnt = (0..n_edges).filter(|&ei| edge_routes[ei].is_none()).count();

    // ── Phase 2.5: 96-Thread Parallel Multi-Recipe Steiner-Aware SEF-PF (100% monotone, 0-conflict verified!) ──
    {
        // Step 2.5a: Evict any residual single-side conflicts first so PAR-SEF operates on a 100.0% 0-conflict grid!
        loop {
            let mut worst: Option<(usize, usize)> = None;
            for ei in 0..n_edges {
                if let Some((ref segs, ref vias, _, _)) = edge_routes[ei] {
                    let nid = all_edges[ei].0;
                    let mut cc = 0usize;
                    for sg in segs { cc += grid.seg_all_conflicts(sg).len(); }
                    for v in vias { cc += grid.via_step_clear(v.x, v.y, nid, v.dia, v.drill, v.clr).len(); }
                    if cc > 0 && worst.map_or(true, |(_, bc)| cc > bc) {
                        worst = Some((ei, cc));
                    }
                }
            }
            let Some((wei, _)) = worst else { break; };
            if let Some((_, _, sids, vids)) = edge_routes[wei].take() {
                for si in sids { grid.remove_seg(si); }
                for vi in vids { grid.remove_via(vi); }
                let (wnid, wia, wib, _) = all_edges[wei];
                update_halo(&mut grid, &ports_by_net[&wnid][wia], 1);
                update_halo(&mut grid, &ports_by_net[&wnid][wib], 1);
            }
        }

        let steiner_pairs = |ei: usize, edges: &[(u32, usize, usize, f64)], eroutes: &[Option<(Vec<Seg>, Vec<Via>, Vec<usize>, Vec<usize>)>], max_pairs: usize| -> Vec<(usize, usize)> {
            let (nid, ia, ib, _) = edges[ei];
            let plist = &ports_by_net[&nid];
            if plist[ib].layer == 99 || plist.len() <= 2 {
                return vec![(ia, ib)];
            }
            let np = plist.len();
            let mut uf: Vec<usize> = (0..np).collect();
            fn uff(uf: &mut [usize], mut x: usize) -> usize {
                while uf[x] != x { uf[x] = uf[uf[x]]; x = uf[x]; }
                x
            }
            for (oei, &(onid, oa, ob, _)) in edges.iter().enumerate() {
                if oei != ei && onid == nid && eroutes[oei].is_some() && plist[ob].layer != 99 {
                    let ra = uff(&mut uf, oa);
                    let rb = uff(&mut uf, ob);
                    if ra != rb { uf[rb] = ra; }
                }
            }
            let ra = uff(&mut uf, ia);
            let rb = uff(&mut uf, ib);
            if ra == rb {
                return vec![(ia, ib)];
            }
            let ca: Vec<usize> = (0..np).filter(|&p| plist[p].layer != 99 && uff(&mut uf, p) == ra).collect();
            let cb: Vec<usize> = (0..np).filter(|&p| plist[p].layer != 99 && uff(&mut uf, p) == rb).collect();
            let mut cands: Vec<(i64, usize, usize)> = Vec::new();
            for &a in &ca {
                for &b in &cb {
                    let dx = (plist[a].gx - plist[b].gx) as i64;
                    let dy = (plist[a].gy - plist[b].gy) as i64;
                    cands.push((dx * dx + dy * dy, a, b));
                }
            }
            cands.sort_unstable();
            let mut out = Vec::new();
            for &(_, a, b) in cands.iter().take(max_pairs) {
                if !out.contains(&(a, b)) && !out.contains(&(b, a)) {
                    out.push((a, b));
                }
            }
            if !out.contains(&(ia, ib)) && !out.contains(&(ib, ia)) {
                out.insert(0, (ia, ib));
                out.truncate(max_pairs);
            }
            if out.is_empty() { out.push((ia, ib)); }
            out
        };

        for h in grid.hist.iter_mut() { *h /= 4; }
        for vh in grid.via_hist.iter_mut() { *vh /= 2; }

        let t_par_all = std::time::Instant::now();
        let max_workers = std::thread::available_parallelism().map(|n| n.get().min(96)).unwrap_or(16);

        // ── Phase 2.5A: 96-Core Parallel Lazy-Shield BFS-Lexicographic Shove (BFS-LEX-SHOVE) ──
        // Locks ei + each displaced neighbor in BFS/DFS order with high minimum-perturbation penalty
        // (1500..6400); whenever a downstream edge tci traps, lazily adds tci to per-worker shields
        // (fixed=true) and restarts so every prior shove steers 1..3 cells around tci in O(1)!
        if false {
            let p0_tab: [i32; 12] = [4200, 2400, 1200, 600, 300, 150, 6400, 1800, 900, 450, 220, 95];
            let ps_tab: [i32; 8]  = [4800, 3200, 2200, 6400, 1500, 3800, 2800, 5600];
            let mut bls_stale = 0usize;
            for bls_rd in 0..14usize {
                h2d_cache.clear();
                let mut c_gain = 0usize;
                for ei in 0..n_edges {
                    if edge_routes[ei].is_some() { continue; }
                    let (nid, orig_a, orig_b, _) = all_edges[ei];
                    let net = &nets[&nid]; let pl = &ports_by_net[&nid];
                    for (pa, pb) in steiner_pairs(ei, &all_edges, &edge_routes, 8) {
                        stamp_id += 8;
                        let got = route_edge(&grid, net, &pl[pa], &pl[pb], false, 0, 360_000, ei, &mut g_score, &mut parent, &mut seen, stamp_id, &mut h2d_cache, true)
                            .or_else(|| if pl[pb].layer != 99 { stamp_id += 8; route_edge(&grid, net, &pl[pb], &pl[pa], false, 0, 360_000, ei, &mut g_score, &mut parent, &mut seen, stamp_id, &mut h2d_cache, true) } else { None });
                        if let Some((cs, cv)) = got {
                            let si: Vec<usize> = cs.iter().map(|&s| grid.add_seg(s)).collect();
                            let vi: Vec<usize> = cv.iter().map(|&v| grid.add_via(v)).collect();
                            edge_routes[ei] = Some((cs, cv, si, vi));
                            if !edge_conflicts(&grid, &edge_routes[ei], nid) {
                                update_halo(&mut grid, &pl[orig_a], -1);
                                update_halo(&mut grid, &pl[orig_b], -1);
                                let d = if pl[pb].layer == 99 { all_edges[ei].3 } else { ((pl[pa].gx - pl[pb].gx) as f64).hypot((pl[pa].gy - pl[pb].gy) as f64) };
                                all_edges[ei] = (nid, pa, pb, d);
                                c_gain += 1; break;
                            } else if let Some((_, _, si, vi)) = edge_routes[ei].take() {
                                for s in si { grid.remove_seg(s); } for v in vi { grid.remove_via(v); }
                            }
                        }
                    }
                }
                let rem_b: Vec<usize> = (0..n_edges).filter(|&i| edge_routes[i].is_none()).collect();
                if rem_b.is_empty() || rem_b.len() > 28 { break; }
                let rpe = (max_workers / rem_b.len().max(1)).max(4).min(96);
                let mut bjobs: Vec<(usize, usize, usize, usize, i32, i32, usize)> = Vec::new();
                for &ei in &rem_b {
                    let pairs = steiner_pairs(ei, &all_edges, &edge_routes, 8);
                    for r in 0..rpe {
                        let (pa, pb) = pairs[(r + bls_rd) % pairs.len()];
                        let pr0 = p0_tab[(r + bls_rd * 3) % p0_tab.len()];
                        let prs = ps_tab[(r * 3 + bls_rd * 5) % ps_tab.len()];
                        let jid = bjobs.len();
                        bjobs.push((jid, ei, pa, pb, pr0, prs, r + bls_rd * 7));
                    }
                }
                let rsnap: Vec<Option<(Vec<Seg>, Vec<Via>)>> = edge_routes.iter().map(|o| o.as_ref().map(|(s, v, _, _)| (s.clone(), v.clone()))).collect();
                let svsnap: Vec<(Vec<usize>, Vec<usize>)> = edge_routes.iter().map(|o| o.as_ref().map(|(_, _, si, vi)| (si.clone(), vi.clone())).unwrap_or_default()).collect();
                let won_b: Vec<std::sync::atomic::AtomicBool> = (0..n_edges).map(|_| std::sync::atomic::AtomicBool::new(false)).collect();
                let (gref, eref, nref, pref, rsref, svref, wref) = (&grid, &all_edges, &nets, &ports_by_net, &rsnap, &svsnap, &won_b);
                type BWin = (usize, usize, usize, usize, Vec<(usize, Vec<Seg>, Vec<Via>)>);
                let mut bwins: Vec<BWin> = Vec::new();
                let t_rd = std::time::Instant::now();
                let cap_b = if bls_stale >= 1 { 26.0f64 } else { 18.0 };
                for ch in bjobs.chunks(max_workers) {
                    let cw: Vec<Option<BWin>> = std::thread::scope(|sc| {
                        let hs: Vec<_> = ch.iter().copied().map(|(jid, ei, pa, pb, pr0, prs, fl)| {
                            sc.spawn(move || -> Option<BWin> {
                                if wref[ei].load(std::sync::atomic::Ordering::Relaxed) { return None; }
                                let te = std::time::Instant::now();
                                let mut lgs = vec![i32::MAX; NL * NXY];
                                let mut lpa = vec![-1i32; NL * NXY];
                                let mut lsn = vec![0u32; NL * NXY];
                                let mut lh2: HashMap<(u16, usize), Vec<i32>> = HashMap::new();
                                let mut lst: u32 = 16;
                                let mut lg = gref.clone();
                                lg.hist.fill(0); lg.via_hist.fill(0);
                                if fl >= 2 && (fl & 1) == 1 {
                                    let salt = (fl as u64).wrapping_mul(0x9E37_79B9_7F4A_7C15) ^ (jid as u64).wrapping_mul(0xBF58_476D_1CE4_E5B9);
                                    let amp = match (fl >> 1) & 3 { 0 => 18u16, 1 => 42, 2 => 85, _ => 150 };
                                    for lj in 0..NL {
                                        let lb = if (fl % 5) == lj { amp } else { 0 };
                                        for ty in 0..(NY / 14 + 1) {
                                            for tx in 0..(NX / 14 + 1) {
                                                let mut z = salt ^ ((lj as u64) << 32) ^ ((ty as u64) << 16) ^ (tx as u64);
                                                z = z.wrapping_mul(0xD6E8_FEB8_6659_FD93); z ^= z >> 32;
                                                let jit = ((z as u16) % amp).saturating_add(lb);
                                                if jit == 0 { continue; }
                                                for y in (ty * 14)..((ty + 1) * 14).min(NY) {
                                                    let row = (lj * NY + y) * NX;
                                                    for x in (tx * 14)..((tx + 1) * 14).min(NX) { lg.hist[row + x] = jit; }
                                                }
                                            }
                                        }
                                    }
                                }
                                // SPECCTRA / FreeRouting In-Place Priority-Promotion Shove:
                                // Every routed edge in `locked` is fixed=true in `lg`. When popped edge `ci` succeeds,
                                // lock `ci` and enqueue any displaced soft edges `nc`. When `ci` is trapped by >=1 locked
                                // edge(s), temporarily soften `locked` edges (with +4500 hist guard so A* crosses the
                                // MINIMUM 1 locked blocker `k`), unlock ONLY `{k}`, bump +320 contention hist so `k` takes
                                // its alternate corridor, lock `ci` (priority-promoted ahead of `k`!), and re-enqueue `{k}`!
                                let mut locked: HashMap<usize, (Vec<Seg>, Vec<Via>, Vec<usize>, Vec<usize>)> = HashMap::new();
                                let mut evicted: std::collections::HashSet<usize> = std::collections::HashSet::new();
                                let mut promo_cnt: HashMap<usize, u16> = HashMap::new();
                                let mut q: std::collections::VecDeque<usize> = std::collections::VecDeque::new();
                                q.push_back(ei);
                                evicted.insert(ei);
                                let mut steps = 0usize;
                                while let Some(ci) = q.pop_front() {
                                    if locked.contains_key(&ci) { continue; }
                                    if wref[ei].load(std::sync::atomic::Ordering::Relaxed) || te.elapsed().as_secs_f64() > cap_b { return None; }
                                    let (cn, mut ca, mut cb, _) = eref[ci];
                                    if ci == ei { ca = pa; cb = pb; }
                                    else if !evicted.contains(&ci) {
                                        let cur_opt = rsref[ci].as_ref().map(|(os, ov)| (os.clone(), ov.clone(), svref[ci].0.clone(), svref[ci].1.clone()));
                                        if !edge_conflicts(&lg, &cur_opt, cn) { continue; }
                                        let (ref si, ref vi) = svref[ci];
                                        for &s in si { lg.remove_seg(s); } for &v in vi { lg.remove_via(v); }
                                        evicted.insert(ci);
                                    }
                                    steps += 1;
                                    if steps > 260 || evicted.len() > 160 { return None; }
                                    let cnet = &nref[&cn]; let cpl = &pref[&cn];
                                    let rev = ((fl + steps) & 1) == 1 && cpl[cb].layer != 99;
                                    let (qa, qb) = if !rev { (&cpl[ca], &cpl[cb]) } else { (&cpl[cb], &cpl[ca]) };
                                    let pr_u = if ci == ei { pr0 } else { prs };
                                    lst += 8;
                                    let got = (if ci != ei && (fl & 4) == 0 {
                                        route_edge(&lg, cnet, qa, qb, false, 0, 170_000, ci, &mut lgs, &mut lpa, &mut lsn, lst, &mut lh2, true)
                                    } else { None })
                                    .or_else(|| { lst += 8; route_edge(&lg, cnet, qa, qb, true, pr_u, 340_000, ci, &mut lgs, &mut lpa, &mut lsn, lst, &mut lh2, true) })
                                    .or_else(|| if cpl[cb].layer != 99 { lst += 8; route_edge(&lg, cnet, qb, qa, true, pr_u, 340_000, ci, &mut lgs, &mut lpa, &mut lsn, lst, &mut lh2, true) } else { None })
                                    .or_else(|| { lst += 8; route_edge(&lg, cnet, qa, qb, true, 260, 420_000, ci, &mut lgs, &mut lpa, &mut lsn, lst, &mut lh2, true) });

                                    let (ns, nv) = if let Some(pair) = got {
                                        pair
                                    } else {
                                        // IN-PLACE PRIORITY PROMOTION: ci was trapped by >=1 locked edge!
                                        // Cap promotions per edge at 8 to prevent 2-cycles (escalating hist breaks ties!).
                                        let pc = promo_cnt.entry(ci).or_insert(0);
                                        *pc += 1;
                                        if *pc > 8 || locked.is_empty() { return None; }
                                        // Temporarily soften all locked edges (except edges already promoted > 6x) + add temporary +3800 hist shield
                                        let mut tmp_h: Vec<(usize, u16)> = Vec::new();
                                        let lkeys: Vec<usize> = locked.keys().copied().collect();
                                        for &lk in &lkeys {
                                            let (os, ov, si, vi) = locked.remove(&lk).unwrap();
                                            for s in si { lg.remove_seg(s); } for v in vi { lg.remove_via(v); }
                                            let nsi: Vec<usize> = os.iter().map(|&s| {
                                                let st = (s.x2 - s.x1).abs().max((s.y2 - s.y1).abs()).max(1);
                                                for k in 0..=st {
                                                    let n = idx(s.layer, s.x1 + (s.x2 - s.x1) * k / st, s.y1 + (s.y2 - s.y1) * k / st);
                                                    let old = lg.hist[n]; let nw = old.saturating_add(3800);
                                                    if nw != old { lg.hist[n] = nw; tmp_h.push((n, nw - old)); }
                                                }
                                                let mut sc = s; sc.fixed = false; sc.edge_idx = lk; lg.add_seg(sc)
                                            }).collect();
                                            let nvi: Vec<usize> = ov.iter().map(|&v| {
                                                for dy in -4i32..=4 { for dx in -4i32..=4 {
                                                    let hx = v.x + dx; let hy = v.y + dy;
                                                    if hx >= 0 && hx < NX as i32 && hy >= 0 && hy < NY as i32 {
                                                        for vl in 0..NL {
                                                            let n = idx(vl, hx, hy);
                                                            let old = lg.hist[n]; let nw = old.saturating_add(1800);
                                                            if nw != old { lg.hist[n] = nw; tmp_h.push((n, nw - old)); }
                                                        }
                                                    }
                                                }}
                                                let mut vc = v; vc.fixed = false; vc.edge_idx = lk; lg.add_via(vc)
                                            }).collect();
                                            locked.insert(lk, (os, ov, nsi, nvi));
                                        }
                                        lst += 8;
                                        let pgot = route_edge(&lg, cnet, qa, qb, true, prs.max(2400), 420_000, ci, &mut lgs, &mut lpa, &mut lsn, lst, &mut lh2, true)
                                            .or_else(|| if cpl[cb].layer != 99 { lst += 8; route_edge(&lg, cnet, qb, qa, true, prs.max(2400), 420_000, ci, &mut lgs, &mut lpa, &mut lsn, lst, &mut lh2, true) } else { None });
                                        for (n, d) in tmp_h.into_iter().rev() { lg.hist[n] = lg.hist[n].saturating_sub(d); }
                                        let Some((ps, pv)) = pgot else { return None; };
                                        // Identify which locked edges {lk} were crossed; unlock ONLY those, re-harden all other locked edges!
                                        let mut hit_lk: Vec<usize> = Vec::new();
                                        for sg in &ps { for c in lg.seg_all_conflicts(sg) {
                                            if c == usize::MAX { return None; }
                                            if locked.contains_key(&c) && !hit_lk.contains(&c) { hit_lk.push(c); }
                                        }}
                                        for v in &pv { for c in lg.via_step_clear(v.x, v.y, cn, v.dia, v.drill, v.clr) {
                                            if c == usize::MAX { return None; }
                                            if locked.contains_key(&c) && !hit_lk.contains(&c) { hit_lk.push(c); }
                                        }}
                                        for &lk in &lkeys {
                                            let (os, ov, si, vi) = locked.remove(&lk).unwrap();
                                            for s in si { lg.remove_seg(s); } for v in vi { lg.remove_via(v); }
                                            if hit_lk.contains(&lk) {
                                                // Re-enqueue lk right at the FRONT of q (with +280 contention hist on ci's cells)!
                                                q.push_front(lk);
                                            } else {
                                                let fsi: Vec<usize> = os.iter().map(|&s| { let mut sf = s; sf.fixed = true; sf.edge_idx = lk; lg.add_seg(sf) }).collect();
                                                let fvi: Vec<usize> = ov.iter().map(|&v| { let mut vf = v; vf.fixed = true; vf.edge_idx = lk; lg.add_via(vf) }).collect();
                                                locked.insert(lk, (os, ov, fsi, fvi));
                                            }
                                        }
                                        // Leave mild contention breadcrumb on ps/pv so unlocked lk explores a different route!
                                        let bc: u16 = 220u16.saturating_mul(*pc);
                                        for s in &ps {
                                            let st = (s.x2 - s.x1).abs().max((s.y2 - s.y1).abs()).max(1);
                                            for k in 0..=st { let n = idx(s.layer, s.x1 + (s.x2 - s.x1) * k / st, s.y1 + (s.y2 - s.y1) * k / st); lg.hist[n] = lg.hist[n].saturating_add(bc); }
                                        }
                                        for v in &pv {
                                            for dy in -5i32..=5 { for dx in -5i32..=5 {
                                                let hx = v.x + dx; let hy = v.y + dy;
                                                if hx >= 0 && hx < NX as i32 && hy >= 0 && hy < NY as i32 { lg.via_hist[xy_idx(hx, hy)] = lg.via_hist[xy_idx(hx, hy)].saturating_add(bc / 3); }
                                            }}
                                        }
                                        (ps, pv)
                                    };

                                    let mut nc = Vec::new();
                                    for sg in &ns { for c in lg.seg_all_conflicts(sg) {
                                        if c == usize::MAX || locked.contains_key(&c) { return None; }
                                        if rsref[c].is_some() && !evicted.contains(&c) && !nc.contains(&c) { nc.push(c); }
                                    }}
                                    for v in &nv { for c in lg.via_step_clear(v.x, v.y, cn, v.dia, v.drill, v.clr) {
                                        if c == usize::MAX || locked.contains_key(&c) { return None; }
                                        if rsref[c].is_some() && !evicted.contains(&c) && !nc.contains(&c) { nc.push(c); }
                                    }}
                                    let fsi: Vec<usize> = ns.iter().map(|&s| { let mut sf = s; sf.edge_idx = ci; sf.fixed = true; lg.add_seg(sf) }).collect();
                                    let fvi: Vec<usize> = nv.iter().map(|&v| { let mut vf = v; vf.edge_idx = ci; vf.fixed = true; lg.add_via(vf) }).collect();
                                    locked.insert(ci, (ns, nv, fsi, fvi));
                                    match (fl >> 1) & 3 {
                                        0 => nc.sort_by(|&a, &b| eref[a].3.partial_cmp(&eref[b].3).unwrap_or(Ordering::Equal)),
                                        1 => nc.reverse(),
                                        2 => { for c in nc.into_iter().rev() { q.push_front(c); } continue; }
                                        _ => {}
                                    }
                                    for c in nc { q.push_back(c); }
                                }
                                // Sanity: every evicted edge must be back in `locked`!
                                if evicted.iter().any(|e| !locked.contains_key(e)) { return None; }
                                wref[ei].store(true, std::sync::atomic::Ordering::Relaxed);
                                let mut patch: Vec<(usize, Vec<Seg>, Vec<Via>)> = locked.into_iter().map(|(ci, (mut s, mut v, _, _))| {
                                    for x in &mut s { x.fixed = false; x.edge_idx = ci; }
                                    for x in &mut v { x.fixed = false; x.edge_idx = ci; }
                                    (ci, s, v)
                                }).collect();
                                patch.sort_by_key(|x| x.0);
                                Some((jid, ei, pa, pb, patch))
                            })
                        }).collect();
                        hs.into_iter().map(|h| h.join().ok().flatten()).collect()
                    });
                    for w in cw.into_iter().flatten() { bwins.push(w); }
                }
                bwins.sort_by_key(|w| (w.4.len(), w.1, w.0));
                let mut touched: std::collections::HashSet<usize> = std::collections::HashSet::new();
                let mut b_gain = 0usize;
                for (_jid, ei, pa, pb, patch) in bwins {
                    if edge_routes[ei].is_some() || patch.iter().any(|(ci, _, _)| touched.contains(ci)) { continue; }
                    let mut bk = Vec::new();
                    for &(ci, _, _) in &patch {
                        let prev = edge_routes[ci].take().map(|(os, ov, si, vi)| { for s in si { grid.remove_seg(s); } for v in vi { grid.remove_via(v); } (os, ov) });
                        bk.push((ci, prev));
                    }
                    for &(ci, ref ns, ref nv) in &patch {
                        let si: Vec<usize> = ns.iter().map(|&s| grid.add_seg(s)).collect();
                        let vi: Vec<usize> = nv.iter().map(|&v| grid.add_via(v)).collect();
                        edge_routes[ci] = Some((ns.clone(), nv.clone(), si, vi));
                    }
                    if patch.iter().all(|&(ci, _, _)| !edge_conflicts(&grid, &edge_routes[ci], all_edges[ci].0)) {
                        let (nid, oa, ob, _) = all_edges[ei]; let pl = &ports_by_net[&nid];
                        update_halo(&mut grid, &pl[oa], -1); update_halo(&mut grid, &pl[ob], -1);
                        let d = if pl[pb].layer == 99 { all_edges[ei].3 } else { ((pl[pa].gx - pl[pb].gx) as f64).hypot((pl[pa].gy - pl[pb].gy) as f64) };
                        all_edges[ei] = (nid, pa, pb, d);
                        for &(ci, _, _) in &patch { touched.insert(ci); }
                        b_gain += 1;
                        eprintln!("  BFS-LEX-SHOVE[r{}] WIN {} (shoved={})", bls_rd, nets[&nid].name, patch.len());
                    } else {
                        for &(ci, _, _) in &patch { if let Some((_, _, si, vi)) = edge_routes[ci].take() { for s in si { grid.remove_seg(s); } for v in vi { grid.remove_via(v); } } }
                        for (ci, prev) in bk { if let Some((os, ov)) = prev {
                            let si: Vec<usize> = os.iter().map(|&s| grid.add_seg(s)).collect();
                            let vi: Vec<usize> = ov.iter().map(|&v| grid.add_via(v)).collect();
                            edge_routes[ci] = Some((os, ov, si, vi));
                        }}
                    }
                }
                let ok_now = edge_routes.iter().filter(|x| x.is_some()).count();
                eprintln!("After BFS-LEX-SHOVE[r{}] ({:.1}s, {}t): +{} (clean={} shove={}) -> routed={}/{} (rem={})",
                    bls_rd, t_rd.elapsed().as_secs_f64(), max_workers, c_gain + b_gain, c_gain, b_gain, ok_now, n_edges, n_edges - ok_now);
                if c_gain + b_gain == 0 {
                    bls_stale += 1;
                    if bls_stale >= 3 { break; }
                } else { bls_stale = 0; }
            }
        }

        let seed_table: [i32; 16] = [180, 420, 95, 950, 280, 55, 680, 140, 1800, 35, 360, 1300, 75, 2800, 220, 4200];
        let mut stale_rounds = 0usize;

        for sef_round in 0..80usize {
            h2d_cache.clear();
            let mut clean_sweep_gain = 0usize;
            for ei in 0..n_edges {
                if edge_routes[ei].is_some() { continue; }
                let (nid, orig_a, orig_b, _) = all_edges[ei];
                let net = &nets[&nid];
                let plist = &ports_by_net[&nid];
                let pairs = if finish_extra.is_some() { vec![(orig_a, orig_b)] } else { steiner_pairs(ei, &all_edges, &edge_routes, 10) };
                for (pa_i, pb_i) in pairs {
                    stamp_id += 8;
                    let got = route_edge(&grid, net, &plist[pa_i], &plist[pb_i], false, 0, 360_000, ei, &mut g_score, &mut parent, &mut seen, stamp_id, &mut h2d_cache, true)
                        .or_else(|| {
                            if plist[pb_i].layer != 99 {
                                stamp_id += 8;
                                route_edge(&grid, net, &plist[pb_i], &plist[pa_i], false, 0, 360_000, ei, &mut g_score, &mut parent, &mut seen, stamp_id, &mut h2d_cache, true)
                            } else { None }
                        });
                    if let Some((cs, cv)) = got {
                        let sids: Vec<usize> = cs.iter().map(|&s| grid.add_seg(s)).collect();
                        let vids: Vec<usize> = cv.iter().map(|&v| grid.add_via(v)).collect();
                        edge_routes[ei] = Some((cs, cv, sids, vids));
                        if !edge_conflicts(&grid, &edge_routes[ei], nid) {
                            update_halo(&mut grid, &plist[orig_a], -1);
                            update_halo(&mut grid, &plist[orig_b], -1);
                            let d = if plist[pb_i].layer == 99 { all_edges[ei].3 } else {
                                ((plist[pa_i].gx - plist[pb_i].gx) as f64).hypot((plist[pa_i].gy - plist[pb_i].gy) as f64)
                            };
                            all_edges[ei] = (nid, pa_i, pb_i, d);
                            clean_sweep_gain += 1;
                            break;
                        } else if let Some((_, _, sids, vids)) = edge_routes[ei].take() {
                            for si in sids { grid.remove_seg(si); }
                            for vi in vids { grid.remove_via(vi); }
                        }
                    }
                }
            }

            let mut rem2: Vec<usize> = (0..n_edges).filter(|&ei| edge_routes[ei].is_none()).collect();
            conflict_cnt = rem2.len();
            if conflict_cnt == 0 {
                eprintln!("PAR-SEF CONVERGED TO {}/{} (LITERAL 0 FAILED!!) at round {} ({:.1}s)!!", n_edges, n_edges, sef_round, t_par_all.elapsed().as_secs_f64());
                break;
            }
            let sef_secs: f64 = env::var("CHARM_SEF_SECS").ok().and_then(|v| v.parse().ok()).unwrap_or(if finish_extra.is_some() { 320.0 } else { 300.0 });
            if t_par_all.elapsed().as_secs_f64() > sef_secs {
                break;
            }
            rem2.sort_by(|&a, &b| all_edges[a].3.partial_cmp(&all_edges[b].3).unwrap_or(Ordering::Equal));

            if sef_round > 0 {
                for h in grid.hist.iter_mut() { *h /= 2; }
                for vh in grid.via_hist.iter_mut() { *vh /= 2; }
            }

            let finale = stale_rounds >= 2 || (rem2.len() <= 8 && sef_round >= 1);
            let hyper = finale || stale_rounds >= 1 || (rem2.len() <= 10 && sef_round >= 10);
            let ultra = hyper || sef_round >= 6 || rem2.len() <= 16;
            let deep = ultra || sef_round >= 3 || rem2.len() <= 28;
            let cl_cap = if finale { 420usize } else if hyper { 340 } else if ultra { 240 } else if deep { 160 } else { 110 };
            let max_it_s = if finale { 300usize } else if hyper { 180 } else if ultra { 110 } else if deep { 68 } else { 44 };
            let te_cap = if finale { if finish_extra.is_some() { 54.0f64 } else { 72.0 } } else if hyper { 38.0 } else if ultra { 22.0 } else if deep { 14.0 } else { 9.0 };
            let recipes_per_edge = (max_workers / rem2.len().max(1)).max(2).min(96);
            let mut jobs: Vec<(usize, usize, usize, usize, i32, i32, u16, usize, usize, usize, f64)> = Vec::new();
            for &ei in &rem2 {
                let pairs = steiner_pairs(ei, &all_edges, &edge_routes, 8);
                for r in 0..recipes_per_edge {
                    let (pa_i, pb_i) = pairs[(r + sef_round) % pairs.len()];
                    let si = (sef_round * 3 + r * 5 + ei) % seed_table.len();
                    let p_seed = seed_table[si];
                    let p_base = match (r + sef_round) & 7 { 0 => 32, 1 => 68, 2 => 135, 3 => 270, 4 => 540, 5 => 1080, 6 => 2100, _ => 3800 };
                    let h_inc: u16 = match (r + sef_round * 2) % 4 { 0 => 22, 1 => 48, 2 => 96, _ => 175 };
                    let cl_cap_r = match (r + sef_round * 3) % 4 { 0 => 32usize, 1 => 68, 2 => 140, _ => cl_cap };
                    let flip = r + sef_round * 3;
                    let jid = jobs.len();
                    jobs.push((jid, ei, pa_i, pb_i, p_seed, p_base, h_inc, flip, cl_cap_r, max_it_s, te_cap));
                }
            }

            let route_snap: Vec<Option<(Vec<Seg>, Vec<Via>)>> = edge_routes.iter()
                .map(|opt| opt.as_ref().map(|(s, v, _, _)| (s.clone(), v.clone())))
                .collect();
            let sids_vids_snap: Vec<(Vec<usize>, Vec<usize>)> = edge_routes.iter()
                .map(|opt| opt.as_ref().map(|(_, _, si, vi)| (si.clone(), vi.clone())).unwrap_or_default())
                .collect();
            let grid_ref = &grid;
            let edges_ref = &all_edges;
            let nets_ref = &nets;
            let ports_ref = &ports_by_net;
            let rsnap_ref = &route_snap;
            let svsnap_ref = &sids_vids_snap;

            type WinPatch = (usize, usize, usize, usize, Vec<(usize, usize, usize, Vec<Seg>, Vec<Via>)>);
            let won_ei: Vec<std::sync::atomic::AtomicBool> = (0..n_edges).map(|_| std::sync::atomic::AtomicBool::new(false)).collect();
            let won_ref = &won_ei;
            let t_rd = std::time::Instant::now();
            let mut wins: Vec<WinPatch> = Vec::new();
            for chunk in jobs.chunks(max_workers) {
                let chunk_wins: Vec<Option<WinPatch>> = std::thread::scope(|scope| {
                    let handles: Vec<_> = chunk.iter().copied().map(|(jid, ei, pa_i, pb_i, p_seed, p_base, h_inc, flip, cl_cap_j, max_it_j, te_cap_j)| {
                        scope.spawn(move || -> Option<WinPatch> {
                            let t_e = std::time::Instant::now();
                            let mut lg = grid_ref.clone();
                            // Clean-slate history for all lock_ei workers (and half of non-lock workers) so high-pres2
                            // minimum-perturbation rip-up stays inside tiny 3..27-edge bubbles instead of blowing up to 200+!
                            if (flip & 1) == 1 || (flip & 2) != 0 {
                                lg.hist.fill(0);
                                lg.via_hist.fill(0);
                            }
                            let mut lg_score = vec![i32::MAX; NL * NXY];
                            let mut lparent = vec![-1i32; NL * NXY];
                            let mut lseen = vec![0u32; NL * NXY];
                            let mut lh2d: HashMap<(u16, usize), Vec<i32>> = HashMap::new();
                            let mut lstamp: u32 = 16;

                            let nid = edges_ref[ei].0;
                            let net = &nets_ref[&nid];
                            let plist = &ports_ref[&nid];
                            let (sa, sb) = if (flip & 1) == 0 || plist[pb_i].layer == 99 { (&plist[pa_i], &plist[pb_i]) } else { (&plist[pb_i], &plist[pa_i]) };
                            let seed_exp = if ultra { 550_000 } else { 360_000 };
                            // Multi-corridor diversity: for flip >= 2, inject mild coarse-tile random jitter into lg.hist
                            // for the seed A* (then clear) so 12..96 workers per edge explore genuinely distinct routes & layers!
                            if flip >= 2 && (flip & 3) != 1 {
                                let salt = (flip as u64).wrapping_mul(0x9E37_79B9_7F4A_7C15) ^ (jid as u64).wrapping_mul(0xBF58_476D_1CE4_E5B9);
                                let amp = if (flip & 1) == 0 { 16u16 } else { 38u16 };
                                for l_j in 0..NL {
                                    let l_bias = if (flip % 5) == (l_j + 1) { amp } else { 0 };
                                    for ty in 0..((NY + 15) / 16) {
                                        for tx in 0..((NX + 15) / 16) {
                                            let mut h = salt ^ ((l_j as u64) << 24) ^ ((ty as u64) << 12) ^ (tx as u64);
                                            h = h.wrapping_mul(0x94D0_49BB_1331_11EB);
                                            let v = (((h >> 48) as u16) % amp).saturating_add(l_bias);
                                            if v == 0 { continue; }
                                            let y0 = ty * 16; let y1 = (y0 + 16).min(NY);
                                            let x0 = tx * 16; let x1 = (x0 + 16).min(NX);
                                            for gy in y0..y1 {
                                                let base = l_j * NXY + gy * NX;
                                                for gx in x0..x1 {
                                                    lg.hist[base + gx] = lg.hist[base + gx].saturating_add(v);
                                                }
                                            }
                                        }
                                    }
                                }
                            }
                            // Ball-evict-first recipe (1/3 of workers): pre-clear 1.2mm escape halo around sa & sb so
                            // fine-pitch pins escape cleanly on iter 0, then re-route evicted neighbors around ei!
                            let mut pre_evicted: Vec<usize> = Vec::new();
                            if (flip % 3) == 2 && !net.is_rf {
                                let br = if (flip & 1) == 0 { 16i32 } else { 26i32 };
                                let mut cand_ev: Vec<usize> = Vec::new();
                                for (ci, opt) in rsnap_ref.iter().enumerate() {
                                    if ci == ei || nets_ref[&edges_ref[ci].0].is_rf { continue; }
                                    if let Some((ref os, ref ov)) = *opt {
                                        let near = ov.iter().any(|v| ((v.x - sa.gx).abs() <= br && (v.y - sa.gy).abs() <= br)
                                            || (sb.layer != 99 && (v.x - sb.gx).abs() <= br && (v.y - sb.gy).abs() <= br))
                                            || os.iter().any(|s| (s.layer == sa.layer && (s.x1 - sa.gx).abs() <= br && (s.y1 - sa.gy).abs() <= br)
                                                || (sb.layer != 99 && s.layer == sb.layer && (s.x1 - sb.gx).abs() <= br && (s.y1 - sb.gy).abs() <= br));
                                        if near { cand_ev.push(ci); }
                                    }
                                }
                                if !cand_ev.is_empty() && cand_ev.len() <= 28 {
                                    for &ci in &cand_ev {
                                        let (ref si, ref vi) = svsnap_ref[ci];
                                        for &s in si { lg.remove_seg(s); }
                                        for &v in vi { lg.remove_via(v); }
                                        pre_evicted.push(ci);
                                    }
                                }
                            }
                            lstamp += 8;
                            let (seed_s, seed_v) = if !pre_evicted.is_empty() {
                                route_edge(&lg, net, sa, sb, false, 0, seed_exp, ei, &mut lg_score, &mut lparent, &mut lseen, lstamp, &mut lh2d, true)
                                    .or_else(|| {
                                        lstamp += 8;
                                        route_edge(&lg, net, sa, sb, true, p_seed, seed_exp, ei, &mut lg_score, &mut lparent, &mut lseen, lstamp, &mut lh2d, true)
                                    })
                            } else {
                                route_edge(&lg, net, sa, sb, true, p_seed, seed_exp, ei, &mut lg_score, &mut lparent, &mut lseen, lstamp, &mut lh2d, true)
                            }.or_else(|| {
                                    if plist[pb_i].layer != 99 {
                                        lstamp += 8;
                                        route_edge(&lg, net, sb, sa, true, p_seed, seed_exp, ei, &mut lg_score, &mut lparent, &mut lseen, lstamp, &mut lh2d, true)
                                    } else { None }
                                })?;
                            if flip >= 2 && (flip & 3) != 1 {
                                lg.hist.copy_from_slice(&grid_ref.hist);
                                if (flip & 1) == 1 || (flip & 2) != 0 { lg.hist.fill(0); lg.via_hist.fill(0); }
                            }

                            let mut active: Vec<usize> = vec![ei];
                            let mut lroutes: HashMap<usize, Option<(Vec<Seg>, Vec<Via>, Vec<usize>, Vec<usize>)>> = HashMap::new();
                            for &ci in &pre_evicted {
                                if !active.contains(&ci) { active.push(ci); }
                                lroutes.insert(ci, None);
                            }
                            for sg in &seed_s {
                                for c in lg.seg_all_conflicts(sg) {
                                    if c == usize::MAX || rsnap_ref[c].is_none() { return None; }
                                    if !active.contains(&c) { active.push(c); }
                                }
                            }
                            for v in &seed_v {
                                for c in lg.via_step_clear(v.x, v.y, nid, v.dia, v.drill, v.clr) {
                                    if c == usize::MAX || rsnap_ref[c].is_none() { return None; }
                                    if !active.contains(&c) { active.push(c); }
                                }
                            }
                            if active.len() > cl_cap_j { return None; }
                            for &ci in &active[1..] {
                                if lroutes.contains_key(&ci) { continue; }
                                if let Some((ref os, ref ov)) = rsnap_ref[ci] {
                                    let (ref si, ref vi) = svsnap_ref[ci];
                                    lroutes.insert(ci, Some((os.clone(), ov.clone(), si.clone(), vi.clone())));
                                }
                            }
                            // Lexicographic Non-Trapping Lock-EI (half of workers): lock ei's clean-escaped seed as fixed=true
                            // so displaced neighbors MUST reroute around ei (e.g. hop to In2/In3). If locking ei traps ANY
                            // displaced neighbor ci (e.g. a via too close to ci's pad), shield ci as fixed=true and re-seed ei
                            // (up to 4 iterations) so ei automatically shifts 1..3 cells away and leaves ci 100% routable!
                            let mut lock_ei = (flip & 1) == 1 && active.len() <= 40 && pre_evicted.is_empty();
                            let mut cur_seed_s = seed_s;
                            let mut cur_seed_v = seed_v;
                            let mut shielded: Vec<(usize, Vec<usize>, Vec<usize>)> = Vec::new();
                            if lock_ei {
                                for _sh in 0..4usize {
                                    let ts: Vec<usize> = cur_seed_s.iter().map(|&s| { let mut sf = s; sf.fixed = true; lg.add_seg(sf) }).collect();
                                    let tv: Vec<usize> = cur_seed_v.iter().map(|&v| { let mut vf = v; vf.fixed = true; lg.add_via(vf) }).collect();
                                    let mut trapped: Option<usize> = None;
                                    for &ci in &active[1..] {
                                        let (cn, ca, cb, _) = edges_ref[ci];
                                        let cnet = &nets_ref[&cn]; let cpl = &ports_ref[&cn];
                                        if cpl[cb].layer == 99 { continue; }
                                        lstamp += 8;
                                        if route_edge(&lg, cnet, &cpl[ca], &cpl[cb], true, 90, 260_000, ci, &mut lg_score, &mut lparent, &mut lseen, lstamp, &mut lh2d, true).is_none() {
                                            trapped = Some(ci);
                                            break;
                                        }
                                    }
                                    for s in ts { lg.remove_seg(s); }
                                    for v in tv { lg.remove_via(v); }
                                    let Some(tci) = trapped else { break; };
                                    // Shield tci as fixed=true and re-seed ei around it!
                                    if let Some(Some((os, ov, si, vi))) = lroutes.remove(&tci) {
                                        for s in si { lg.remove_seg(s); }
                                        for v in vi { lg.remove_via(v); }
                                        let fsi: Vec<usize> = os.iter().map(|&s| { let mut sf = s; sf.fixed = true; lg.add_seg(sf) }).collect();
                                        let fvi: Vec<usize> = ov.iter().map(|&v| { let mut vf = v; vf.fixed = true; lg.add_via(vf) }).collect();
                                        shielded.push((tci, fsi, fvi));
                                    } else { lock_ei = false; break; }
                                    lstamp += 8;
                                    let Some((ns, nv)) = route_edge(&lg, net, sa, sb, true, p_seed, seed_exp, ei, &mut lg_score, &mut lparent, &mut lseen, lstamp, &mut lh2d, true)
                                        .or_else(|| { lstamp += 8; route_edge(&lg, net, sb, sa, true, p_seed, seed_exp, ei, &mut lg_score, &mut lparent, &mut lseen, lstamp, &mut lh2d, true) })
                                    else { lock_ei = false; break; };
                                    cur_seed_s = ns; cur_seed_v = nv;
                                    active.truncate(1);
                                    lroutes.clear();
                                    let mut bad_s = false;
                                    for sg in &cur_seed_s {
                                        for c in lg.seg_all_conflicts(sg) {
                                            if c == usize::MAX || rsnap_ref[c].is_none() { bad_s = true; break; }
                                            if !active.contains(&c) { active.push(c); }
                                        }
                                    }
                                    for v in &cur_seed_v {
                                        for c in lg.via_step_clear(v.x, v.y, nid, v.dia, v.drill, v.clr) {
                                            if c == usize::MAX || rsnap_ref[c].is_none() { bad_s = true; break; }
                                            if !active.contains(&c) { active.push(c); }
                                        }
                                    }
                                    if bad_s || active.len() > cl_cap_j.max(48) { lock_ei = false; break; }
                                    for &ci in &active[1..] {
                                        if let Some((ref os, ref ov)) = rsnap_ref[ci] {
                                            let (ref si, ref vi) = svsnap_ref[ci];
                                            lroutes.insert(ci, Some((os.clone(), ov.clone(), si.clone(), vi.clone())));
                                        }
                                    }
                                }
                                // Restore shielded edges back to normal soft routes (now conflict-free with cur_seed!)
                                // Record their fresh sids/vids in lroutes so any later cluster expansion removes the right handles!
                                for (tci, fsi, fvi) in shielded {
                                    for s in fsi { lg.remove_seg(s); }
                                    for v in fvi { lg.remove_via(v); }
                                    if let Some((ref os, ref ov)) = rsnap_ref[tci] {
                                        let si: Vec<usize> = os.iter().map(|&s| { let mut sc = s; sc.edge_idx = tci; lg.add_seg(sc) }).collect();
                                        let vi: Vec<usize> = ov.iter().map(|&v| { let mut vc = v; vc.edge_idx = tci; lg.add_via(vc) }).collect();
                                        lroutes.insert(tci, Some((os.clone(), ov.clone(), si, vi)));
                                    }
                                }
                                if !lock_ei { return None; }
                            }
                            let mut locked_2nd: Option<usize> = None;
                            let sids0: Vec<usize> = cur_seed_s.iter().map(|&s| { let mut sf = s; sf.fixed = lock_ei; lg.add_seg(sf) }).collect();
                            let vids0: Vec<usize> = cur_seed_v.iter().map(|&v| { let mut vf = v; vf.fixed = lock_ei; lg.add_via(vf) }).collect();
                            lroutes.insert(ei, Some((cur_seed_s, cur_seed_v, sids0, vids0)));

                            if !lock_ei && active.len() <= 10 && (flip & 4) != 0 {
                                let mut snap_tiny: Vec<(usize, Option<(Vec<Seg>, Vec<Via>)>)> = Vec::new();
                                for &ci in &active {
                                    let pr = if let Some(Some((os, ov, sids, vids))) = lroutes.insert(ci, None) {
                                        for si in sids { lg.remove_seg(si); }
                                        for vi in vids { lg.remove_via(vi); }
                                        Some((os, ov))
                                    } else { None };
                                    snap_tiny.push((ci, pr));
                                }
                                let mut all_tiny_ok = true;
                                for &ci in &active {
                                    let cnid = edges_ref[ci].0;
                                    let (cia, cib) = if ci == ei { (pa_i, pb_i) } else { (edges_ref[ci].1, edges_ref[ci].2) };
                                    let cnet = &nets_ref[&cnid];
                                    let cpl = &ports_ref[&cnid];
                                    lstamp += 8;
                                    let got = route_edge(&lg, cnet, &cpl[cia], &cpl[cib], false, 0, 280_000, ci, &mut lg_score, &mut lparent, &mut lseen, lstamp, &mut lh2d, true)
                                        .or_else(|| {
                                            if cpl[cib].layer != 99 {
                                                lstamp += 8;
                                                route_edge(&lg, cnet, &cpl[cib], &cpl[cia], false, 0, 280_000, ci, &mut lg_score, &mut lparent, &mut lseen, lstamp, &mut lh2d, true)
                                            } else { None }
                                        });
                                    if let Some((cs, cv)) = got {
                                        let sids: Vec<usize> = cs.iter().map(|&s| lg.add_seg(s)).collect();
                                        let vids: Vec<usize> = cv.iter().map(|&v| lg.add_via(v)).collect();
                                        lroutes.insert(ci, Some((cs, cv, sids, vids)));
                                        if edge_conflicts(&lg, lroutes.get(&ci).unwrap(), cnid) {
                                            all_tiny_ok = false;
                                            break;
                                        }
                                    } else {
                                        all_tiny_ok = false;
                                        break;
                                    }
                                }
                                if all_tiny_ok {
                                    let patch: Vec<(usize, usize, usize, Vec<Seg>, Vec<Via>)> = active.iter().map(|&ci| {
                                        let (ref s, ref v, _, _) = *lroutes.get(&ci).unwrap().as_ref().unwrap();
                                        let (ca, cb) = if ci == ei { (pa_i, pb_i) } else { (edges_ref[ci].1, edges_ref[ci].2) };
                                        (ci, ca, cb, s.clone(), v.clone())
                                    }).collect();
                                    won_ref[ei].store(true, std::sync::atomic::Ordering::Relaxed);
                                    return Some((jid, ei, pa_i, pb_i, patch));
                                }
                                for &ci in &active {
                                    if let Some(Some((_, _, sids, vids))) = lroutes.insert(ci, None) {
                                        for si in sids { lg.remove_seg(si); }
                                        for vi in vids { lg.remove_via(vi); }
                                    }
                                }
                                for (ci, pr) in snap_tiny {
                                    if let Some((os, ov)) = pr {
                                        let sids: Vec<usize> = os.iter().map(|&s| lg.add_seg(s)).collect();
                                        let vids: Vec<usize> = ov.iter().map(|&v| lg.add_via(v)).collect();
                                        lroutes.insert(ci, Some((os, ov, sids, vids)));
                                    }
                                }
                            }

                            let exp_s = if lock_ei && ultra { 360_000 } else if ultra { 240_000 } else { 180_000 };
                            let mut lpair: HashMap<usize, (usize, usize)> = HashMap::new();
                            lpair.insert(ei, (pa_i, pb_i));
                            let mut converged = false;
                            for it2 in 1..=max_it_j {
                                if won_ref[ei].load(std::sync::atomic::Ordering::Relaxed) || t_e.elapsed().as_secs_f64() > te_cap_j { break; }
                                let mut confl2: Vec<usize> = active.iter().copied().filter(|&ci| {
                                    match lroutes.get(&ci) {
                                        Some(opt) if opt.is_some() => edge_conflicts(&lg, opt, edges_ref[ci].0),
                                        _ => true,
                                    }
                                }).collect();
                                if confl2.is_empty() { won_ref[ei].store(true, std::sync::atomic::Ordering::Relaxed); converged = true; break; }
                                let clen = confl2.len();
                                // Conflict-point ball expansion: when stalled on <=4 tight edges, evict up to 4 clean soft
                                // non-RF bystanders sitting right beside the collision cell so locked via/escape pairs breathe!
                                if clen <= 4 && (it2 == 14 || it2 == 28 || it2 == 48 || it2 == 76) && active.len() + 5 <= cl_cap_j {
                                    let c0 = confl2[it2 % clen];
                                    let cn0 = edges_ref[c0].0;
                                    let mut hot: Option<(i32, i32, usize)> = None;
                                    if let Some(Some((ref ss, ref vv, _, _))) = lroutes.get(&c0) {
                                        for v in vv {
                                            if !lg.via_step_clear(v.x, v.y, cn0, v.dia, v.drill, v.clr).is_empty() {
                                                hot = Some((v.x, v.y, 99)); break;
                                            }
                                        }
                                        if hot.is_none() {
                                            for s in ss {
                                                if !lg.seg_all_conflicts(s).is_empty() {
                                                    hot = Some(((s.x1 + s.x2) / 2, (s.y1 + s.y2) / 2, s.layer)); break;
                                                }
                                            }
                                        }
                                    }
                                    if let Some((hx, hy, hl)) = hot {
                                        let mut added_b = 0usize;
                                        for (bi, bopt) in rsnap_ref.iter().enumerate() {
                                            if added_b >= 5 || active.len() >= cl_cap_j { break; }
                                            if active.contains(&bi) || nets_ref[&edges_ref[bi].0].is_rf { continue; }
                                            if let Some((ref bs, ref bv)) = *bopt {
                                                let near_b = bv.iter().any(|v| (v.x - hx).abs() <= 13 && (v.y - hy).abs() <= 13)
                                                    || bs.iter().any(|s| (hl == 99 || s.layer == hl)
                                                        && s.x1.min(s.x2) - 9 <= hx && s.x1.max(s.x2) + 9 >= hx
                                                        && s.y1.min(s.y2) - 9 <= hy && s.y1.max(s.y2) + 9 >= hy);
                                                if near_b {
                                                    let (ref si, ref vi) = svsnap_ref[bi];
                                                    for &s in si { lg.remove_seg(s); }
                                                    for &v in vi { lg.remove_via(v); }
                                                    active.push(bi);
                                                    lroutes.insert(bi, None);
                                                    added_b += 1;
                                                }
                                            }
                                        }
                                    }
                                }
                                if clen > 1 {
                                    confl2.rotate_left((it2 * (1 + (flip % 7))) % clen);
                                }
                                let (p_base_eff, p_rate_s) = if lock_ei {
                                    // High initial overlap penalty (1600..6400 = 160..640 grid steps) keeps displaced nets inside
                                    // ultra-compact 3..27-edge local bubbles and prefers clean 0-conflict detours immediately!
                                    let pb_l = match (flip >> 1) & 3 { 0 => 32, 1 => 75, 2 => 180, _ => 480 };
                                    let pr_l = match (flip >> 3) & 3 { 0 => 1.035_f64, 1 => 1.055, 2 => 1.080, _ => 1.110 };
                                    (pb_l, pr_l)
                                } else {
                                    (p_base, match (flip >> 1) & 3 { 0 => 1.095_f64, 1 => 1.125, 2 => 1.155, _ => 1.190 })
                                };
                                let pres2 = ((p_base_eff as f64) * p_rate_s.powi(it2 as i32)).round().min(if lock_ei { 28000.0 } else { 22000.0 }) as i32;
                                let h_inc_eff: u16 = if lock_ei { h_inc.saturating_mul(4).max(180) } else { h_inc };
                                // Depth-2 Lexicographic Lock: on 1/4 of workers, once lock_ei narrows conflicts down to <=3 edges,
                                // lock the hardest remaining edge too (provided it only hits soft edges) to break 2-edge deadlocks!
                                if lock_ei && locked_2nd.is_none() && (flip & 4) != 0 && it2 >= 36 && clen >= 2 && clen <= 3 {
                                    let c2 = confl2[0];
                                    if c2 != ei {
                                        if let Some(Some((os2, ov2, si2, vi2))) = lroutes.insert(c2, None) {
                                            for s in si2 { lg.remove_seg(s); }
                                            for v in vi2 { lg.remove_via(v); }
                                            let s2: Vec<usize> = os2.iter().map(|&s| { let mut sf = s; sf.fixed = true; lg.add_seg(sf) }).collect();
                                            let v2: Vec<usize> = ov2.iter().map(|&v| { let mut vf = v; vf.fixed = true; lg.add_via(vf) }).collect();
                                            lroutes.insert(c2, Some((os2, ov2, s2, v2)));
                                            locked_2nd = Some(c2);
                                        }
                                    }
                                }
                                for &ci in &confl2 {
                                    if (lock_ei && ci == ei) || locked_2nd == Some(ci) { continue; }
                                    if won_ref[ei].load(std::sync::atomic::Ordering::Relaxed) || t_e.elapsed().as_secs_f64() > te_cap_j { break; }
                                    let cnid = edges_ref[ci].0;
                                    if let Some(opt) = lroutes.get(&ci) {
                                        if opt.is_some() && !edge_conflicts(&lg, opt, cnid) { continue; }
                                    }
                                    if let Some(Some((ref segs, ref vias, _, _))) = lroutes.get(&ci) {
                                        let segs_c = segs.clone();
                                        let vias_c = vias.clone();
                                        for sg in &segs_c {
                                            if !lg.seg_all_conflicts(sg).is_empty() {
                                                let steps = (sg.x2 - sg.x1).abs().max((sg.y2 - sg.y1).abs()).max(1);
                                                let shw = sg.width * 0.5;
                                                for k in 0..=steps {
                                                    let gx = sg.x1 + (sg.x2 - sg.x1) * k / steps;
                                                    let gy = sg.y1 + (sg.y2 - sg.y1) * k / steps;
                                                    if !lg.has_step_conflict(sg.layer, gx, gy, gx, gy, cnid, shw, sg.clr) { continue; }
                                                    let nn = idx(sg.layer, gx, gy);
                                                    lg.hist[nn] = lg.hist[nn].saturating_add(h_inc_eff);
                                                    let hh = (h_inc_eff / 2).max(1);
                                                    for &(dxh, dyh) in &[(-1i32,0),(1,0),(0,-1),(0,1)] {
                                                        let hx = gx + dxh; let hy = gy + dyh;
                                                        if hx >= 0 && hx < NX as i32 && hy >= 0 && hy < NY as i32 {
                                                            let hn = idx(sg.layer, hx, hy);
                                                            lg.hist[hn] = lg.hist[hn].saturating_add(hh);
                                                        }
                                                    }
                                                }
                                            }
                                        }
                                        for v in &vias_c {
                                            if !lg.via_step_clear(v.x, v.y, cnid, v.dia, v.drill, v.clr).is_empty() {
                                                let hh = (h_inc_eff / 2).max(1);
                                                let vh_hi = (h_inc_eff / 5).max(8);
                                                let vh_lo = (h_inc_eff / 10).max(4);
                                                // Full 0.542mm (8.13-cell, d2<=68) via exclusion disk so pair vias 3..8 cells apart negotiate cleanly!
                                                for dyh in -8i32..=8 {
                                                    for dxh in -8i32..=8 {
                                                        let d2 = dxh * dxh + dyh * dyh;
                                                        if d2 > 68 { continue; }
                                                        let hx = v.x + dxh; let hy = v.y + dyh;
                                                        if hx < 0 || hx >= NX as i32 || hy < 0 || hy >= NY as i32 { continue; }
                                                        lg.via_hist[xy_idx(hx, hy)] = lg.via_hist[xy_idx(hx, hy)].saturating_add(if d2 <= 16 { vh_hi } else { vh_lo });
                                                        if d2 <= 28 {
                                                            for vl in 0..NL {
                                                                let hn = idx(vl, hx, hy);
                                                                lg.hist[hn] = lg.hist[hn].saturating_add(if d2 <= 6 { h_inc } else { hh });
                                                            }
                                                        }
                                                    }
                                                }
                                            }
                                        }
                                    }
                                    let prev_ci = if let Some(Some((os, ov, sids, vids))) = lroutes.insert(ci, None) {
                                        for si in sids { lg.remove_seg(si); }
                                        for vi in vids { lg.remove_via(vi); }
                                        Some((os, ov))
                                    } else { None };

                                    let cnet = &nets_ref[&cnid];
                                    let cpl = &ports_ref[&cnid];
                                    // Intra-cluster Steiner re-pairing for >=3-pin nets (frees long cross-chip chords!):
                                    let (orig_cia, orig_cib) = lpair.get(&ci).copied().unwrap_or((edges_ref[ci].1, edges_ref[ci].2));
                                    let (mut cia, mut cib) = (orig_cia, orig_cib);
                                    if cpl[cib].layer != 99 && cpl.len() >= 3 && (it2 % 5) == 4 {
                                        let np = cpl.len();
                                        let mut uf: Vec<usize> = (0..np).collect();
                                        fn uff_s(u: &mut [usize], mut z: usize) -> usize { while u[z] != z { u[z] = u[u[z]]; z = u[z]; } z }
                                        for (oi, &(onid, oa, ob, _)) in edges_ref.iter().enumerate() {
                                            if oi == ci || onid != cnid || cpl[ob].layer == 99 { continue; }
                                            // Must count ALL other edges of cnid (even currently-unrouted ones in active) using their
                                            // assigned lpair so the spanning tree invariant (np-1 cycle-free edges) is 100% preserved!
                                            let has_r = lroutes.contains_key(&oi) || rsnap_ref[oi].is_some();
                                            if has_r {
                                                let (oa2, ob2) = lpair.get(&oi).copied().unwrap_or((oa, ob));
                                                let ra = uff_s(&mut uf, oa2); let rb = uff_s(&mut uf, ob2);
                                                if ra != rb { uf[ra] = rb; }
                                            }
                                        }
                                        let ra0 = uff_s(&mut uf, cia); let rb0 = uff_s(&mut uf, cib);
                                        if ra0 != rb0 {
                                            let mut sp: Vec<(i64, usize, usize)> = Vec::new();
                                            for a in 0..np {
                                                if cpl[a].layer == 99 || uff_s(&mut uf, a) != ra0 { continue; }
                                                for b in 0..np {
                                                    if cpl[b].layer == 99 || uff_s(&mut uf, b) != rb0 { continue; }
                                                    let dx = (cpl[a].gx - cpl[b].gx) as i64;
                                                    let dy = (cpl[a].gy - cpl[b].gy) as i64;
                                                    sp.push((dx * dx + dy * dy, a, b));
                                                }
                                            }
                                            sp.sort_unstable();
                                            if !sp.is_empty() {
                                                let pick = if ((it2 + flip) & 1) == 0 { 0 } else { (it2 / 5 + flip) % sp.len().min(4) };
                                                cia = sp[pick].1; cib = sp[pick].2;
                                            }
                                        }
                                    }
                                    let rev = ((it2 + flip) & 1) == 1 && cpl[cib].layer != 99;
                                    let (qa, qb) = if !rev { (&cpl[cia], &cpl[cib]) } else { (&cpl[cib], &cpl[cia]) };
                                    let fb = it2 >= 8;
                                    if (clen <= 3 && (it2 & 3) == 3) || (pres2 >= 2800 && (it2 & 3) == 0) {
                                        lstamp += 8;
                                        if let Some((cs, cv)) = route_edge(&lg, cnet, qa, qb, false, 0, 130_000, ci, &mut lg_score, &mut lparent, &mut lseen, lstamp, &mut lh2d, true) {
                                            if (cia, cib) != (orig_cia, orig_cib) { lpair.insert(ci, (cia, cib)); }
                                            let sids: Vec<usize> = cs.iter().map(|&s| lg.add_seg(s)).collect();
                                            let vids: Vec<usize> = cv.iter().map(|&v| lg.add_via(v)).collect();
                                            lroutes.insert(ci, Some((cs, cv, sids, vids)));
                                            if !edge_conflicts(&lg, lroutes.get(&ci).unwrap(), cnid) {
                                                continue;
                                            }
                                            lpair.insert(ci, (orig_cia, orig_cib));
                                            if let Some(Some((_, _, sids, vids))) = lroutes.insert(ci, None) {
                                                for si in sids { lg.remove_seg(si); }
                                                for vi in vids { lg.remove_via(vi); }
                                            }
                                        }
                                    }
                                    lstamp += 8;
                                    if let Some((segs, vias)) = route_edge(&lg, cnet, qa, qb, true, pres2, exp_s, ci, &mut lg_score, &mut lparent, &mut lseen, lstamp, &mut lh2d, fb)
                                        .or_else(|| {
                                            if cpl[cib].layer != 99 {
                                                lstamp += 8;
                                                route_edge(&lg, cnet, qb, qa, true, pres2, exp_s, ci, &mut lg_score, &mut lparent, &mut lseen, lstamp, &mut lh2d, fb)
                                            } else { None }
                                        })
                                    {
                                        let mut bad_ext = false;
                                        let mut new_c: Vec<usize> = Vec::new();
                                        for sg in &segs {
                                            for c in lg.seg_all_conflicts(sg) {
                                                if c == usize::MAX { bad_ext = true; break; }
                                                if !active.contains(&c) {
                                                    if rsnap_ref[c].is_none() || active.len() + new_c.len() >= cl_cap_j { bad_ext = true; break; }
                                                    if !new_c.contains(&c) { new_c.push(c); }
                                                }
                                            }
                                            if bad_ext { break; }
                                        }
                                        if !bad_ext {
                                            for v in &vias {
                                                for c in lg.via_step_clear(v.x, v.y, cnid, v.dia, v.drill, v.clr) {
                                                    if c == usize::MAX { bad_ext = true; break; }
                                                    if !active.contains(&c) {
                                                        if rsnap_ref[c].is_none() || active.len() + new_c.len() >= cl_cap_j { bad_ext = true; break; }
                                                        if !new_c.contains(&c) { new_c.push(c); }
                                                    }
                                                }
                                                if bad_ext { break; }
                                            }
                                        }
                                        if !bad_ext {
                                            for c in new_c {
                                                if lroutes.contains_key(&c) {
                                                    if !active.contains(&c) { active.push(c); }
                                                } else if let Some((ref os, ref ov)) = rsnap_ref[c] {
                                                    let (ref si, ref vi) = svsnap_ref[c];
                                                    lroutes.insert(c, Some((os.clone(), ov.clone(), si.clone(), vi.clone())));
                                                    active.push(c);
                                                }
                                            }
                                            if (cia, cib) != (orig_cia, orig_cib) { lpair.insert(ci, (cia, cib)); }
                                            let sids: Vec<usize> = segs.iter().map(|&s| lg.add_seg(s)).collect();
                                            let vids: Vec<usize> = vias.iter().map(|&v| lg.add_via(v)).collect();
                                            lroutes.insert(ci, Some((segs, vias, sids, vids)));
                                            continue;
                                        }
                                    }
                                    if let Some((os, ov)) = prev_ci {
                                        let sids: Vec<usize> = os.iter().map(|&s| lg.add_seg(s)).collect();
                                        let vids: Vec<usize> = ov.iter().map(|&v| lg.add_via(v)).collect();
                                        lroutes.insert(ci, Some((os, ov, sids, vids)));
                                    }
                                }
                                if active.iter().all(|&ci| {
                                    lroutes.get(&ci).map_or(false, |o| o.is_some() && !edge_conflicts(&lg, o, edges_ref[ci].0))
                                }) {
                                    converged = true;
                                    break;
                                }
                            }
                            if !converged { return None; }
                            let mut patch: Vec<(usize, usize, usize, Vec<Seg>, Vec<Via>)> = Vec::with_capacity(active.len());
                            for &ci in &active {
                                let opt = lroutes.get(&ci)?;
                                if opt.is_none() || edge_conflicts(&lg, opt, edges_ref[ci].0) { return None; }
                                let (ref s, ref v, _, _) = *opt.as_ref().unwrap();
                                let (ca, cb) = lpair.get(&ci).copied().unwrap_or((edges_ref[ci].1, edges_ref[ci].2));
                                patch.push((ci, ca, cb, s.clone(), v.clone()));
                            }
                            Some((jid, ei, pa_i, pb_i, patch))
                        })
                    }).collect();
                    handles.into_iter().map(|h| h.join().ok().flatten()).collect()
                });
                for w_opt in chunk_wins {
                    if let Some(w) = w_opt { wins.push(w); }
                }
            }

            wins.sort_by_key(|w| (w.4.len(), w.1, w.0));
            let mut touched: std::collections::HashSet<usize> = std::collections::HashSet::new();
            let mut committed = 0usize;
            for (_jid, ei, _pa_i, _pb_i, patch) in wins {
                if edge_routes[ei].is_some() || patch.iter().any(|&(ci, _, _, _, _)| touched.contains(&ci)) {
                    continue;
                }
                let mut backup: Vec<(usize, Option<(Vec<Seg>, Vec<Via>)>)> = Vec::with_capacity(patch.len());
                for &(ci, _, _, _, _) in &patch {
                    let prev = edge_routes[ci].take().map(|(os, ov, sids, vids)| {
                        for si in sids { grid.remove_seg(si); }
                        for vi in vids { grid.remove_via(vi); }
                        (os, ov)
                    });
                    backup.push((ci, prev));
                }
                for &(ci, _, _, ref ns, ref nv) in &patch {
                    let sids: Vec<usize> = ns.iter().map(|&s| grid.add_seg(s)).collect();
                    let vids: Vec<usize> = nv.iter().map(|&v| grid.add_via(v)).collect();
                    edge_routes[ci] = Some((ns.clone(), nv.clone(), sids, vids));
                }
                let tree_ok = {
                    let mut cnets: Vec<u32> = patch.iter().map(|&(ci, _, _, _, _)| all_edges[ci].0).collect();
                    cnets.sort_unstable(); cnets.dedup();
                    cnets.into_iter().all(|cnid| {
                        let cpl = &ports_by_net[&cnid];
                        let np = cpl.len();
                        if np < 3 || cpl.iter().any(|p| p.layer == 99) { return true; }
                        let mut uf: Vec<usize> = (0..np).collect();
                        fn ufc(u: &mut [usize], mut z: usize) -> usize { while u[z] != z { u[z] = u[u[z]]; z = u[z]; } z }
                        for (oi, &(onid, oa, ob, _)) in all_edges.iter().enumerate() {
                            if onid != cnid { continue; }
                            let (a2, b2) = patch.iter().find(|&&(ci, _, _, _, _)| ci == oi).map(|&(_, ca, cb, _, _)| (ca, cb)).unwrap_or((oa, ob));
                            let ra = ufc(&mut uf, a2); let rb = ufc(&mut uf, b2);
                            if ra == rb { return false; } // cycle => disconnected component!
                            uf[ra] = rb;
                        }
                        true
                    })
                };
                let all_clean = tree_ok && patch.iter().all(|&(ci, _, _, _, _)| !edge_conflicts(&grid, &edge_routes[ci], all_edges[ci].0));
                if all_clean {
                    let (nid, orig_a, orig_b, _) = all_edges[ei];
                    let plist = &ports_by_net[&nid];
                    update_halo(&mut grid, &plist[orig_a], -1);
                    update_halo(&mut grid, &plist[orig_b], -1);
                    for &(ci, ca, cb, _, _) in &patch {
                        let cnid = all_edges[ci].0;
                        let cpl = &ports_by_net[&cnid];
                        let d = if cpl[cb].layer == 99 { all_edges[ci].3 } else {
                            ((cpl[ca].gx - cpl[cb].gx) as f64).hypot((cpl[ca].gy - cpl[cb].gy) as f64)
                        };
                        all_edges[ci] = (cnid, ca, cb, d);
                        touched.insert(ci);
                    }
                    committed += 1;
                    eprintln!("  PAR-SEF[r{}] WIN {} (cluster={})", sef_round, nets[&nid].name, patch.len());
                } else {
                    for &(ci, _, _, _, _) in &patch {
                        if let Some((_, _, sids, vids)) = edge_routes[ci].take() {
                            for si in sids { grid.remove_seg(si); }
                            for vi in vids { grid.remove_via(vi); }
                        }
                    }
                    for (ci, prev) in backup {
                        if let Some((os, ov)) = prev {
                            let sids: Vec<usize> = os.iter().map(|&s| grid.add_seg(s)).collect();
                            let vids: Vec<usize> = ov.iter().map(|&v| grid.add_via(v)).collect();
                            edge_routes[ci] = Some((os, ov, sids, vids));
                        }
                    }
                }
            }
            let total_gain = clean_sweep_gain + committed;
            let now_ok = (0..n_edges).filter(|&ei| edge_routes[ei].is_some()).count();
            conflict_cnt = n_edges - now_ok;
            eprintln!("After PAR-SEF[r{}] ({:.1}s, {}t, {} jobs): +{} (clean={} par={}) -> routed={}/{} (rem={})",
                sef_round, t_rd.elapsed().as_secs_f64(), max_workers, jobs.len(), total_gain, clean_sweep_gain, committed, now_ok, n_edges, conflict_cnt);
            if conflict_cnt == 0 { break; }
            if total_gain == 0 {
                stale_rounds += 1;
                if stale_rounds >= if finish_extra.is_some() { 4 } else { 5 } { break; }
            } else {
                stale_rounds = 0;
            }
        }

        // ── Phase 2.55: 64-Universe Parallel Whole-Board Unbounded Warm McMurchie-Ebeling PathFinder (PAR-WARM) ──
        if conflict_cnt > 0 {
            let t_pw_all = std::time::Instant::now();
            let n_univ = std::thread::available_parallelism().map(|n| n.get().min(64)).unwrap_or(16);
            let p_starts: [f64; 8] = [20.0, 35.0, 60.0, 105.0, 175.0, 290.0, 480.0, 820.0];
            let p_rates: [f64; 4] = [1.075, 1.098, 1.125, 1.16];
            let h_incs: [u16; 4] = [14, 26, 44, 72];
            let mut pw_stale = 0usize;

            let pw_secs: f64 = env::var("CHARM_PW_SECS").ok().and_then(|v| v.parse().ok()).unwrap_or(180.0);
            for pw_gen in 0..24usize {
                if conflict_cnt == 0 || t_pw_all.elapsed().as_secs_f64() > pw_secs { break; }
                let base_clean = (0..n_edges).filter(|&ei| edge_routes[ei].is_some() && !edge_conflicts(&grid, &edge_routes[ei], all_edges[ei].0)).count();
                let route_snap: Vec<Option<(Vec<Seg>, Vec<Via>, Vec<usize>, Vec<usize>)>> = edge_routes.clone();
                let edges_snap: Vec<(u32, usize, usize, f64)> = all_edges.clone();
                let grid_ref = &grid;
                let nets_ref = &nets;
                let ports_ref = &ports_by_net;
                let rsnap_ref = &route_snap;
                let esnap_ref = &edges_snap;
                let univ_budget = if base_clean + 12 >= n_edges { 95.0f64 } else { 75.0f64 };
                let found_zero = std::sync::atomic::AtomicBool::new(false);
                let fz_ref = &found_zero;
                let t_gen = std::time::Instant::now();

                type UnivRes = (usize, usize, Vec<(u32, usize, usize, f64)>, Vec<Option<(Vec<Seg>, Vec<Via>)>>);
                let best_univ: Option<UnivRes> = std::thread::scope(|scope| {
                    let handles: Vec<_> = (0..n_univ).map(|u| {
                        scope.spawn(move || -> Option<UnivRes> {
                            let t_u = std::time::Instant::now();
                            let mut rng: u64 = 0x9E37_79B9_7F4A_7C15u64
                                .wrapping_add((u as u64).wrapping_mul(0xBF58_476D_1CE4_E5B9))
                                .wrapping_add((pw_gen as u64).wrapping_mul(0x94D0_49BB_1331_11EB));
                            let mut next_r = || -> usize {
                                rng ^= rng << 13;
                                rng ^= rng >> 7;
                                rng ^= rng << 17;
                                rng as usize
                            };

                            let p0 = p_starts[(u + pw_gen) & 7];
                            let pr = p_rates[((u >> 3) + pw_gen) & 3];
                            let hi = h_incs[(u * 3 + pw_gen) & 3];
                            let mut lg = grid_ref.clone();
                            if (u & 1) == 0 {
                                lg.hist.fill(0);
                                lg.via_hist.fill(0);
                            } else {
                                for h in lg.hist.iter_mut() { *h >>= 2; }
                                for vh in lg.via_hist.iter_mut() { *vh >>= 1; }
                            }
                            let mut ler = rsnap_ref.clone();
                            let mut led = esnap_ref.clone();
                            let mut lgs = vec![i32::MAX; NL * NXY];
                            let mut lpa = vec![-1i32; NL * NXY];
                            let mut lsn = vec![0u32; NL * NXY];
                            let mut lh2: HashMap<(u16, usize), Vec<i32>> = HashMap::new();
                            let mut lst: u32 = 16;

                            // Helper: pick a good Steiner component-bridging pair for ei
                            let retarget_steiner = |ei: usize, led_s: &mut [(u32, usize, usize, f64)], ler_s: &[Option<(Vec<Seg>, Vec<Via>, Vec<usize>, Vec<usize>)>], pick: usize| {
                                let (nid, ia, ib, _) = led_s[ei];
                                let plist = &ports_ref[&nid];
                                let np = plist.len();
                                if plist[ib].layer == 99 || np <= 2 { return; }
                                let mut uf: Vec<usize> = (0..np).collect();
                                fn fnd(uf: &mut [usize], mut x: usize) -> usize {
                                    while uf[x] != x { uf[x] = uf[uf[x]]; x = uf[x]; }
                                    x
                                }
                                for (oei, &(onid, oa, ob, _)) in led_s.iter().enumerate() {
                                    if oei != ei && onid == nid && ler_s[oei].is_some() && plist[ob].layer != 99 {
                                        let ra = fnd(&mut uf, oa);
                                        let rb = fnd(&mut uf, ob);
                                        if ra != rb { uf[rb] = ra; }
                                    }
                                }
                                let ra = fnd(&mut uf, ia);
                                let rb = fnd(&mut uf, ib);
                                if ra == rb { return; }
                                let mut cs: Vec<(i64, usize, usize)> = Vec::new();
                                for a in 0..np {
                                    if plist[a].layer == 99 || fnd(&mut uf, a) != ra { continue; }
                                    for b in 0..np {
                                        if plist[b].layer == 99 || fnd(&mut uf, b) != rb { continue; }
                                        let dx = (plist[a].gx - plist[b].gx) as i64;
                                        let dy = (plist[a].gy - plist[b].gy) as i64;
                                        cs.push((dx * dx + dy * dy, a, b));
                                    }
                                }
                                if cs.is_empty() { return; }
                                cs.sort_unstable();
                                let k = pick % cs.len().min(3);
                                let (d2, na, nb) = cs[k];
                                led_s[ei] = (nid, na, nb, (d2 as f64).sqrt());
                            };

                            // Optional 3-edge hotspot kick on 1/3 of universes to escape shallow local minima
                            let mut miss0: Vec<usize> = (0..n_edges).filter(|&ei| ler[ei].is_none()).collect();
                            for i in (1..miss0.len()).rev() {
                                miss0.swap(i, next_r() % (i + 1));
                            }
                            let p_seed_u = (p0 * 1.5).round().max(30.0) as i32;
                            for &ei in &miss0 {
                                if t_u.elapsed().as_secs_f64() > univ_budget * 0.35 { break; }
                                let pick = next_r();
                                retarget_steiner(ei, &mut led, &ler, pick);
                                let (nid, ia, ib, _) = led[ei];
                                let net = &nets_ref[&nid];
                                let pl = &ports_ref[&nid];
                                let rev = (next_r() & 1) == 1 && pl[ib].layer != 99;
                                let (qa, qb) = if !rev { (&pl[ia], &pl[ib]) } else { (&pl[ib], &pl[ia]) };
                                lst += 8;
                                if let Some((segs, vias)) = route_edge(&lg, net, qa, qb, true, p_seed_u, 260_000, ei, &mut lgs, &mut lpa, &mut lsn, lst, &mut lh2, true)
                                    .or_else(|| if pl[ib].layer != 99 { lst += 8; route_edge(&lg, net, qb, qa, true, p_seed_u, 260_000, ei, &mut lgs, &mut lpa, &mut lsn, lst, &mut lh2, true) } else { None })
                                {
                                    let sids: Vec<usize> = segs.iter().map(|&s| lg.add_seg(s)).collect();
                                    let vids: Vec<usize> = vias.iter().map(|&v| lg.add_via(v)).collect();
                                    ler[ei] = Some((segs, vias, sids, vids));
                                }
                            }

                            let mut best_c = usize::MAX;
                            let mut best_s: Option<(Vec<(u32, usize, usize, f64)>, Vec<Option<(Vec<Seg>, Vec<Via>)>>)> = None;
                            let pf_deadline = univ_budget * 0.84;
                            for it in 1..=120usize {
                                if fz_ref.load(std::sync::atomic::Ordering::Relaxed) || t_u.elapsed().as_secs_f64() > pf_deadline { break; }
                                let mut cfl: Vec<usize> = (0..n_edges)
                                    .filter(|&ei| ler[ei].is_none() || edge_conflicts(&lg, &ler[ei], led[ei].0))
                                    .collect();
                                if cfl.is_empty() {
                                    fz_ref.store(true, std::sync::atomic::Ordering::Relaxed);
                                    let snap: Vec<Option<(Vec<Seg>, Vec<Via>)>> = ler.iter()
                                        .map(|o| o.as_ref().map(|(s, v, _, _)| (s.clone(), v.clone())))
                                        .collect();
                                    return Some((n_edges, u, led, snap));
                                }
                                if cfl.len() < best_c {
                                    best_c = cfl.len();
                                    best_s = Some((
                                        led.clone(),
                                        ler.iter().map(|o| o.as_ref().map(|(s, v, _, _)| (s.clone(), v.clone()))).collect(),
                                    ));
                                }
                                for i in (1..cfl.len()).rev() {
                                    cfl.swap(i, next_r() % (i + 1));
                                }
                                let pres = (p0 * pr.powi(it as i32)).round().min(9600.0) as i32;
                                let exp_u = if cfl.len() <= 16 { 420_000 } else if cfl.len() <= 48 { 260_000 } else { 150_000 };
                                let fb = it >= 4 || cfl.len() <= 32;
                                for &ei in &cfl {
                                    if fz_ref.load(std::sync::atomic::Ordering::Relaxed) || t_u.elapsed().as_secs_f64() > pf_deadline { break; }
                                    let cnid = led[ei].0;
                                    if ler[ei].is_some() && !edge_conflicts(&lg, &ler[ei], cnid) { continue; }
                                    if let Some((ref segs, ref vias, _, _)) = ler[ei] {
                                        for sg in segs {
                                            if !lg.seg_all_conflicts(sg).is_empty() {
                                                let steps = (sg.x2 - sg.x1).abs().max((sg.y2 - sg.y1).abs()).max(1);
                                                let shw = sg.width * 0.5;
                                                for k in 0..=steps {
                                                    let gx = sg.x1 + (sg.x2 - sg.x1) * k / steps;
                                                    let gy = sg.y1 + (sg.y2 - sg.y1) * k / steps;
                                                    if !lg.has_step_conflict(sg.layer, gx, gy, gx, gy, cnid, shw, sg.clr) { continue; }
                                                    let nn = idx(sg.layer, gx, gy);
                                                    lg.hist[nn] = lg.hist[nn].saturating_add(hi);
                                                    let hh = (hi / 2).max(1);
                                                    for &(dxh, dyh) in &[(-1i32,0),(1,0),(0,-1),(0,1)] {
                                                        let hx = gx + dxh; let hy = gy + dyh;
                                                        if hx >= 0 && hx < NX as i32 && hy >= 0 && hy < NY as i32 {
                                                            let hn = idx(sg.layer, hx, hy);
                                                            lg.hist[hn] = lg.hist[hn].saturating_add(hh);
                                                        }
                                                    }
                                                }
                                            }
                                        }
                                        for v in vias {
                                            if !lg.via_step_clear(v.x, v.y, cnid, v.dia, v.drill, v.clr).is_empty() {
                                                let hh = (hi / 2).max(1);
                                                for dyh in -3i32..=3 {
                                                    for dxh in -3i32..=3 {
                                                        let d2 = dxh * dxh + dyh * dyh;
                                                        if d2 > 10 { continue; }
                                                        let hx = v.x + dxh; let hy = v.y + dyh;
                                                        if hx < 0 || hx >= NX as i32 || hy < 0 || hy >= NY as i32 { continue; }
                                                        for vl in 0..NL {
                                                            let hn = idx(vl, hx, hy);
                                                            lg.hist[hn] = lg.hist[hn].saturating_add(if d2 <= 2 { hi } else { hh });
                                                        }
                                                        if d2 <= 5 {
                                                            lg.via_hist[xy_idx(hx, hy)] = lg.via_hist[xy_idx(hx, hy)].saturating_add(if d2 == 0 { 2 } else { 1 });
                                                        }
                                                    }
                                                }
                                            }
                                        }
                                    }
                                    let prev = ler[ei].take().map(|(os, ov, sids, vids)| {
                                        for si in sids { lg.remove_seg(si); }
                                        for vi in vids { lg.remove_via(vi); }
                                        (os, ov)
                                    });
                                    if it % 6 == 0 {
                                        let pk = if it <= 24 { 0 } else { next_r() };
                                        retarget_steiner(ei, &mut led, &ler, pk);
                                    }
                                    let (_, ia, ib, _) = led[ei];
                                    let cnet = &nets_ref[&cnid];
                                    let cpl = &ports_ref[&cnid];
                                    let rev = (next_r() & 1) == 1 && cpl[ib].layer != 99;
                                    let (qa, qb) = if !rev { (&cpl[ia], &cpl[ib]) } else { (&cpl[ib], &cpl[ia]) };
                                    // Only run explicit 0-conflict fallback at high pres every 4th iter (allow_congestion=true already picks 0-conflict paths in 40x fewer pops!)
                                    let clean_first = if pres >= 3200 && (it & 3) == 0 {
                                        lst += 8;
                                        route_edge(&lg, cnet, qa, qb, false, 0, 140_000, ei, &mut lgs, &mut lpa, &mut lsn, lst, &mut lh2, true)
                                    } else { None };
                                    if let Some((segs, vias)) = clean_first
                                        .or_else(|| { lst += 8; route_edge(&lg, cnet, qa, qb, true, pres, exp_u, ei, &mut lgs, &mut lpa, &mut lsn, lst, &mut lh2, fb) })
                                        .or_else(|| if cpl[ib].layer != 99 { lst += 8; route_edge(&lg, cnet, qb, qa, true, pres, exp_u, ei, &mut lgs, &mut lpa, &mut lsn, lst, &mut lh2, fb) } else { None })
                                    {
                                        let sids: Vec<usize> = segs.iter().map(|&s| lg.add_seg(s)).collect();
                                        let vids: Vec<usize> = vias.iter().map(|&v| lg.add_via(v)).collect();
                                        ler[ei] = Some((segs, vias, sids, vids));
                                    } else if let Some((os, ov)) = prev {
                                        let sids: Vec<usize> = os.iter().map(|&s| lg.add_seg(s)).collect();
                                        let vids: Vec<usize> = ov.iter().map(|&v| lg.add_via(v)).collect();
                                        ler[ei] = Some((os, ov, sids, vids));
                                    }
                                }
                            }

                            // Restore best_s, evict worst-first conflicts single-side, and run clean Steiner refill!
                            if let Some((bs_ed, bs_rt)) = best_s {
                                for ei in 0..n_edges {
                                    if let Some((_, _, sids, vids)) = ler[ei].take() {
                                        for si in sids { lg.remove_seg(si); }
                                        for vi in vids { lg.remove_via(vi); }
                                    }
                                }
                                led = bs_ed;
                                for (ei, opt) in bs_rt.into_iter().enumerate() {
                                    if let Some((os, ov)) = opt {
                                        let sids: Vec<usize> = os.iter().map(|&s| lg.add_seg(s)).collect();
                                        let vids: Vec<usize> = ov.iter().map(|&v| lg.add_via(v)).collect();
                                        ler[ei] = Some((os, ov, sids, vids));
                                    }
                                }
                            }
                            loop {
                                let mut worst: Option<(usize, usize)> = None;
                                for ei in 0..n_edges {
                                    if let Some((ref segs, ref vias, _, _)) = ler[ei] {
                                        let nid = led[ei].0;
                                        let mut cc = 0usize;
                                        for sg in segs { cc += lg.seg_all_conflicts(sg).len(); }
                                        for v in vias { cc += lg.via_step_clear(v.x, v.y, nid, v.dia, v.drill, v.clr).len(); }
                                        if cc > 0 && worst.map_or(true, |(_, bc)| cc > bc) {
                                            worst = Some((ei, cc));
                                        }
                                    }
                                }
                                let Some((wei, _)) = worst else { break; };
                                if let Some((_, _, sids, vids)) = ler[wei].take() {
                                    for si in sids { lg.remove_seg(si); }
                                    for vi in vids { lg.remove_via(vi); }
                                }
                            }
                            lh2.clear();
                            let mut rem_u: Vec<usize> = (0..n_edges).filter(|&ei| ler[ei].is_none()).collect();
                            rem_u.sort_by(|&a, &b| led[a].3.partial_cmp(&led[b].3).unwrap_or(Ordering::Equal));
                            for ei in rem_u {
                                if t_u.elapsed().as_secs_f64() > univ_budget { break; }
                                retarget_steiner(ei, &mut led, &ler, 0);
                                let (nid, ia, ib, _) = led[ei];
                                let cnet = &nets_ref[&nid];
                                let cpl = &ports_ref[&nid];
                                lst += 8;
                                if let Some((cs, cv)) = route_edge(&lg, cnet, &cpl[ia], &cpl[ib], false, 0, 300_000, ei, &mut lgs, &mut lpa, &mut lsn, lst, &mut lh2, true)
                                    .or_else(|| if cpl[ib].layer != 99 { lst += 8; route_edge(&lg, cnet, &cpl[ib], &cpl[ia], false, 0, 300_000, ei, &mut lgs, &mut lpa, &mut lsn, lst, &mut lh2, true) } else { None })
                                {
                                    let sids: Vec<usize> = cs.iter().map(|&s| lg.add_seg(s)).collect();
                                    let vids: Vec<usize> = cv.iter().map(|&v| lg.add_via(v)).collect();
                                    ler[ei] = Some((cs, cv, sids, vids));
                                    if edge_conflicts(&lg, &ler[ei], nid) {
                                        if let Some((_, _, sids, vids)) = ler[ei].take() {
                                            for si in sids { lg.remove_seg(si); }
                                            for vi in vids { lg.remove_via(vi); }
                                        }
                                    }
                                }
                            }
                            let clean_cnt = (0..n_edges).filter(|&ei| ler[ei].is_some() && !edge_conflicts(&lg, &ler[ei], led[ei].0)).count();
                            if clean_cnt <= base_clean { return None; }
                            let snap: Vec<Option<(Vec<Seg>, Vec<Via>)>> = ler.iter()
                                .map(|o| o.as_ref().map(|(s, v, _, _)| (s.clone(), v.clone())))
                                .collect();
                            Some((clean_cnt, u, led, snap))
                        })
                    }).collect();
                    let mut best: Option<UnivRes> = None;
                    for h in handles {
                        if let Ok(Some(res)) = h.join() {
                            if best.as_ref().map_or(true, |b| (res.0, usize::MAX - res.1) > (b.0, usize::MAX - b.1)) {
                                best = Some(res);
                            }
                        }
                    }
                    best
                });

                if let Some((new_clean, win_u, new_ed, new_rt)) = best_univ {
                    for ei in 0..n_edges {
                        if let Some((_, _, sids, vids)) = edge_routes[ei].take() {
                            for si in sids { grid.remove_seg(si); }
                            for vi in vids { grid.remove_via(vi); }
                            let (nid, ia, ib, _) = all_edges[ei];
                            update_halo(&mut grid, &ports_by_net[&nid][ia], 1);
                            update_halo(&mut grid, &ports_by_net[&nid][ib], 1);
                        }
                    }
                    all_edges = new_ed;
                    for (ei, opt) in new_rt.into_iter().enumerate() {
                        if let Some((os, ov)) = opt {
                            let sids: Vec<usize> = os.iter().map(|&s| grid.add_seg(s)).collect();
                            let vids: Vec<usize> = ov.iter().map(|&v| grid.add_via(v)).collect();
                            edge_routes[ei] = Some((os, ov, sids, vids));
                            let (nid, ia, ib, _) = all_edges[ei];
                            update_halo(&mut grid, &ports_by_net[&nid][ia], -1);
                            update_halo(&mut grid, &ports_by_net[&nid][ib], -1);
                        }
                    }
                    // Also harvest any extra Steiner clean-sweep edges freed by win_u!
                    h2d_cache.clear();
                    for ei in 0..n_edges {
                        if edge_routes[ei].is_some() { continue; }
                        let (nid, orig_a, orig_b, _) = all_edges[ei];
                        let net = &nets[&nid];
                        let plist = &ports_by_net[&nid];
                        for (pa_i, pb_i) in steiner_pairs(ei, &all_edges, &edge_routes, 10) {
                            stamp_id += 8;
                            if let Some((cs, cv)) = route_edge(&grid, net, &plist[pa_i], &plist[pb_i], false, 0, 360_000, ei, &mut g_score, &mut parent, &mut seen, stamp_id, &mut h2d_cache, true)
                                .or_else(|| if plist[pb_i].layer != 99 { stamp_id += 8; route_edge(&grid, net, &plist[pb_i], &plist[pa_i], false, 0, 360_000, ei, &mut g_score, &mut parent, &mut seen, stamp_id, &mut h2d_cache, true) } else { None })
                            {
                                let sids: Vec<usize> = cs.iter().map(|&s| grid.add_seg(s)).collect();
                                let vids: Vec<usize> = cv.iter().map(|&v| grid.add_via(v)).collect();
                                edge_routes[ei] = Some((cs, cv, sids, vids));
                                if !edge_conflicts(&grid, &edge_routes[ei], nid) {
                                    update_halo(&mut grid, &plist[orig_a], -1);
                                    update_halo(&mut grid, &plist[orig_b], -1);
                                    let d = if plist[pb_i].layer == 99 { all_edges[ei].3 } else {
                                        ((plist[pa_i].gx - plist[pb_i].gx) as f64).hypot((plist[pa_i].gy - plist[pb_i].gy) as f64)
                                    };
                                    all_edges[ei] = (nid, pa_i, pb_i, d);
                                    break;
                                } else if let Some((_, _, sids, vids)) = edge_routes[ei].take() {
                                    for si in sids { grid.remove_seg(si); }
                                    for vi in vids { grid.remove_via(vi); }
                                }
                            }
                        }
                    }
                    let final_gen_ok = (0..n_edges).filter(|&ei| edge_routes[ei].is_some()).count();
                    conflict_cnt = n_edges - final_gen_ok;
                    pw_stale = 0;
                    eprintln!("After PAR-WARM[g{}] ({:.1}s, {}u, win=u{} raw={}): +{} -> routed={}/{} (rem={})",
                        pw_gen, t_gen.elapsed().as_secs_f64(), n_univ, win_u, new_clean, final_gen_ok.saturating_sub(base_clean), final_gen_ok, n_edges, conflict_cnt);
                    if conflict_cnt == 0 {
                        eprintln!("PAR-WARM CONVERGED TO {}/{} (LITERAL 0 FAILED!!) at gen {}!!", n_edges, n_edges, pw_gen);
                        break;
                    }
                } else {
                    pw_stale += 1;
                    eprintln!("After PAR-WARM[g{}] ({:.1}s, {}u): +0 -> stays {}/{} (rem={})",
                        pw_gen, t_gen.elapsed().as_secs_f64(), n_univ, base_clean, n_edges, conflict_cnt);
                    if pw_stale >= 2 { break; }
                }
            }
        }
    }

    // ── Phase 2.6: Final TRR3 after Phase 2.5 PF ──
    if conflict_cnt > 0 {
        let t_trr3 = std::time::Instant::now();
        h2d_cache.clear();
        for _trr3 in 0..3usize {
            if t_trr3.elapsed().as_secs_f64() > 30.0 { break; }
            let missing: Vec<usize> = (0..n_edges).filter(|&ei| edge_routes[ei].is_none() && !nets[&all_edges[ei].0].is_rf).collect();
            if missing.is_empty() { break; }
            let mut gained = 0usize;
            for &ei in &missing {
                if t_trr3.elapsed().as_secs_f64() > 30.0 { break; }
                let (nid, ia, ib, _) = all_edges[ei];
                let net = &nets[&nid];
                let plist = &ports_by_net[&nid];
                stamp_id += 8;
                if let Some((segs, vias)) = route_edge(&grid, net, &plist[ia], &plist[ib], false, 0, 500_000, ei, &mut g_score, &mut parent, &mut seen, stamp_id, &mut h2d_cache, false)
                    .or_else(|| { stamp_id += 8; route_edge(&grid, net, &plist[ib], &plist[ia], false, 0, 500_000, ei, &mut g_score, &mut parent, &mut seen, stamp_id, &mut h2d_cache, false) }) {
                    let sids: Vec<usize> = segs.iter().map(|&s| grid.add_seg(s)).collect();
                    let vids: Vec<usize> = vias.iter().map(|&v| grid.add_via(v)).collect();
                    edge_routes[ei] = Some((segs, vias, sids, vids));
                    gained += 1;
                    continue;
                }
                stamp_id += 8;
                let Some((t_segs, t_vias)) = route_edge(&grid, net, &plist[ia], &plist[ib], true, 4200, 600_000, ei, &mut g_score, &mut parent, &mut seen, stamp_id, &mut h2d_cache, false)
                    .or_else(|| { stamp_id += 8; route_edge(&grid, net, &plist[ib], &plist[ia], true, 4200, 600_000, ei, &mut g_score, &mut parent, &mut seen, stamp_id, &mut h2d_cache, false) }) else { continue; };
                let mut bset: Vec<usize> = Vec::new();
                let mut hit_fixed = false;
                for sg in &t_segs {
                    for c in grid.seg_all_conflicts(sg) {
                        if c == usize::MAX { hit_fixed = true; break; }
                        if !bset.contains(&c) { bset.push(c); }
                    }
                    if hit_fixed { break; }
                }
                for v in &t_vias {
                    for c in grid.via_step_clear(v.x, v.y, nid, v.dia, v.drill, v.clr) {
                        if c == usize::MAX { hit_fixed = true; break; }
                        if !bset.contains(&c) { bset.push(c); }
                    }
                    if hit_fixed { break; }
                }
                if hit_fixed || bset.is_empty() || bset.len() > 32 || bset.iter().any(|&bi| nets[&all_edges[bi].0].is_rf) { continue; }
                let mut saved_b = Vec::new();
                for &bi in &bset {
                    if let Some((bs, bv, bsids, bvids)) = edge_routes[bi].take() {
                        for si in bsids { grid.remove_seg(si); }
                        for vi in bvids { grid.remove_via(vi); }
                        saved_b.push((bi, bs, bv));
                    }
                }
                stamp_id += 8;
                let mut all_ok = false;
                if let Some((es, ev)) = route_edge(&grid, net, &plist[ia], &plist[ib], false, 0, 260_000, ei, &mut g_score, &mut parent, &mut seen, stamp_id, &mut h2d_cache, false)
                    .or_else(|| { stamp_id += 8; route_edge(&grid, net, &plist[ib], &plist[ia], false, 0, 260_000, ei, &mut g_score, &mut parent, &mut seen, stamp_id, &mut h2d_cache, false) }) {
                    let esids: Vec<usize> = es.iter().map(|&s| grid.add_seg(s)).collect();
                    let evids: Vec<usize> = ev.iter().map(|&v| grid.add_via(v)).collect();
                    edge_routes[ei] = Some((es, ev, esids, evids));
                    let mut b_ok = true;
                    let mut placed_b = Vec::new();
                    for &(bi, _, _) in &saved_b {
                        let (bnid, bia, bib, _) = all_edges[bi];
                        let bnet = &nets[&bnid];
                        let bpl = &ports_by_net[&bnid];
                        stamp_id += 8;
                        if let Some((ns, nv)) = route_edge(&grid, bnet, &bpl[bia], &bpl[bib], false, 0, 260_000, bi, &mut g_score, &mut parent, &mut seen, stamp_id, &mut h2d_cache, false)
                            .or_else(|| { stamp_id += 8; route_edge(&grid, bnet, &bpl[bib], &bpl[bia], false, 0, 260_000, bi, &mut g_score, &mut parent, &mut seen, stamp_id, &mut h2d_cache, false) }) {
                            let nsids: Vec<usize> = ns.iter().map(|&s| grid.add_seg(s)).collect();
                            let nvids: Vec<usize> = nv.iter().map(|&v| grid.add_via(v)).collect();
                            edge_routes[bi] = Some((ns, nv, nsids, nvids));
                            placed_b.push(bi);
                        } else {
                            b_ok = false;
                            break;
                        }
                    }
                    if b_ok {
                        all_ok = true;
                        gained += 1;
                    } else {
                        for bi in placed_b {
                            if let Some((_, _, bsids, bvids)) = edge_routes[bi].take() {
                                for si in bsids { grid.remove_seg(si); }
                                for vi in bvids { grid.remove_via(vi); }
                            }
                        }
                        if let Some((_, _, esids, evids)) = edge_routes[ei].take() {
                            for si in esids { grid.remove_seg(si); }
                            for vi in evids { grid.remove_via(vi); }
                        }
                    }
                }
                if !all_ok {
                    for (bi, bs, bv) in saved_b {
                        let bsids: Vec<usize> = bs.iter().map(|&s| grid.add_seg(s)).collect();
                        let bvids: Vec<usize> = bv.iter().map(|&v| grid.add_via(v)).collect();
                        edge_routes[bi] = Some((bs, bv, bsids, bvids));
                    }
                }
            }
            let cur_ok = (0..n_edges).filter(|&ei| edge_routes[ei].is_some()).count();
            eprintln!("Post-PF2.5 TRR3 {}: +{gained} -> {}/{}", _trr3 + 1, cur_ok, n_edges);
            conflict_cnt = n_edges - cur_ok;
            if gained == 0 { break; }
        }
    }

    // ── Phase 2.7: Warm-Restart Targeted Global PathFinder (opt-in via CHARM_WR_SECS) ──
    if env::var("CHARM_WR_SECS").is_ok() && conflict_cnt > 0 {
        // Save 100% clean pre-2.7 checkpoint (only commit warm-restart if total clean routed edges STRICTLY increases!)
        let clean_before = (0..n_edges).filter(|&ei| edge_routes[ei].is_some() && !edge_conflicts(&grid, &edge_routes[ei], all_edges[ei].0)).count();
        let snap_pre27: Vec<Option<(Vec<Seg>, Vec<Via>)>> = edge_routes.iter().map(|opt| opt.as_ref().map(|(s, v, _, _)| (s.clone(), v.clone()))).collect();
        for h in grid.hist.iter_mut() { *h >>= 2; }
        for vh in grid.via_hist.iter_mut() { *vh >>= 1; }
        let t_wr = std::time::Instant::now();
        let mut best_wr_clean = clean_before;
        let mut best_wr_snap: Option<Vec<Option<(Vec<Seg>, Vec<Via>)>>> = None;
        let wr_secs: f64 = env::var("CHARM_WR_SECS").ok().and_then(|v| v.parse().ok()).unwrap_or(75.0);
        for wr_it in 1..=65usize {
            if t_wr.elapsed().as_secs_f64() > wr_secs { break; }
            let mut c_wr: Vec<usize> = (0..n_edges).filter(|&ei| edge_routes[ei].is_none() || edge_conflicts(&grid, &edge_routes[ei], all_edges[ei].0)).collect();
            if c_wr.is_empty() {
                eprintln!("Phase 2.7 Warm-Restart PF CONVERGED TO 0 CONFLICTS at iter {} ({:.1}s)!!", wr_it - 1, t_wr.elapsed().as_secs_f64());
                best_wr_clean = n_edges;
                best_wr_snap = Some(edge_routes.iter().map(|opt| opt.as_ref().map(|(s, v, _, _)| (s.clone(), v.clone()))).collect());
                break;
            }
            let c_wr_len = c_wr.len();
            c_wr.rotate_left((wr_it * 5) % c_wr_len);
            let pres_w = ((55.0_f64 * 1.075_f64.powi(wr_it as i32)).round() as i32).min(2400);
            let h_inc_w: u16 = if wr_it <= 20 { 12 } else if wr_it <= 45 { 26 } else { 45 };
            let exp_w = if c_wr.len() <= 20 { 420_000 } else if c_wr.len() <= 60 { 220_000 } else { 120_000 };
            for &ei in &c_wr {
                if t_wr.elapsed().as_secs_f64() > wr_secs { break; }
                if edge_routes[ei].is_some() && !edge_conflicts(&grid, &edge_routes[ei], all_edges[ei].0) { continue; }
                let (nid, ia, ib, _) = all_edges[ei];
                if let Some((ref segs, ref vias, _, _)) = edge_routes[ei] {
                    for sg in segs {
                        if !grid.seg_all_conflicts(sg).is_empty() {
                            let steps = (sg.x2 - sg.x1).abs().max((sg.y2 - sg.y1).abs()).max(1);
                            let shw = sg.width * 0.5;
                            for k in 0..=steps {
                                let gx = sg.x1 + (sg.x2 - sg.x1) * k / steps;
                                let gy = sg.y1 + (sg.y2 - sg.y1) * k / steps;
                                if !grid.has_step_conflict(sg.layer, gx, gy, gx, gy, nid, shw, sg.clr) { continue; }
                                for dy_h in -1i32..=1 {
                                    for dx_h in -1i32..=1 {
                                        let hx = gx + dx_h; let hy = gy + dy_h;
                                        if hx >= 0 && hx < NX as i32 && hy >= 0 && hy < NY as i32 {
                                            let hn = idx(sg.layer, hx, hy);
                                            grid.hist[hn] = grid.hist[hn].saturating_add(if dx_h == 0 && dy_h == 0 { h_inc_w } else { h_inc_w / 2 });
                                        }
                                    }
                                }
                            }
                        }
                    }
                    for v in vias {
                        if !grid.via_step_clear(v.x, v.y, nid, v.dia, v.drill, v.clr).is_empty() {
                            for dy_h in -3i32..=3 {
                                for dx_h in -3i32..=3 {
                                    if dx_h * dx_h + dy_h * dy_h > 10 { continue; }
                                    let hx = v.x + dx_h; let hy = v.y + dy_h;
                                    if hx < 0 || hx >= NX as i32 || hy < 0 || hy >= NY as i32 { continue; }
                                    for l in 0..NL {
                                        let hn = idx(l, hx, hy);
                                        grid.hist[hn] = grid.hist[hn].saturating_add(h_inc_w / 2);
                                    }
                                    grid.via_hist[xy_idx(hx, hy)] = grid.via_hist[xy_idx(hx, hy)].saturating_add(1);
                                }
                            }
                        }
                    }
                }
                let mut prev_r = None;
                if let Some((os, ov, sids, vids)) = edge_routes[ei].take() {
                    for si in sids { grid.remove_seg(si); }
                    for vi in vids { grid.remove_via(vi); }
                    prev_r = Some((os, ov));
                }
                let net = &nets[&nid];
                let plist = &ports_by_net[&nid];
                let (pa, pb) = if (wr_it & 1) == 0 { (&plist[ia], &plist[ib]) } else { (&plist[ib], &plist[ia]) };
                // Try 0-conflict clean route FIRST, else negotiated congested route!
                stamp_id += 8;
                let res = route_edge(&grid, net, pa, pb, false, 0, 140_000, ei, &mut g_score, &mut parent, &mut seen, stamp_id, &mut h2d_cache, false)
                    .or_else(|| { stamp_id += 8; route_edge(&grid, net, pa, pb, true, pres_w, exp_w, ei, &mut g_score, &mut parent, &mut seen, stamp_id, &mut h2d_cache, false) })
                    .or_else(|| { stamp_id += 8; route_edge(&grid, net, pb, pa, true, pres_w, exp_w, ei, &mut g_score, &mut parent, &mut seen, stamp_id, &mut h2d_cache, false) });
                if let Some((segs, vias)) = res {
                    let sids: Vec<usize> = segs.iter().map(|&s| grid.add_seg(s)).collect();
                    let vids: Vec<usize> = vias.iter().map(|&v| grid.add_via(v)).collect();
                    edge_routes[ei] = Some((segs, vias, sids, vids));
                } else if let Some((os, ov)) = prev_r {
                    let sids: Vec<usize> = os.iter().map(|&s| grid.add_seg(s)).collect();
                    let vids: Vec<usize> = ov.iter().map(|&v| grid.add_via(v)).collect();
                    edge_routes[ei] = Some((os, ov, sids, vids));
                }
            }
            let now_clean = (0..n_edges).filter(|&ei| edge_routes[ei].is_some() && !edge_conflicts(&grid, &edge_routes[ei], all_edges[ei].0)).count();
            if wr_it == 1 || wr_it % 10 == 0 || now_clean > best_wr_clean {
                eprintln!("  Warm-PF iter {} ({:.1}s): clean={}/{} confl={}", wr_it, t_wr.elapsed().as_secs_f64(), now_clean, n_edges, n_edges - now_clean);
            }
            if now_clean > best_wr_clean {
                best_wr_clean = now_clean;
                best_wr_snap = Some(edge_routes.iter().map(|opt| opt.as_ref().map(|(s, v, _, _)| (s.clone(), v.clone()))).collect());
            }
        }
        let chosen = best_wr_snap.unwrap_or(snap_pre27);
        for ei in 0..n_edges {
            if let Some((_, _, sids, vids)) = edge_routes[ei].take() {
                for si in sids { grid.remove_seg(si); }
                for vi in vids { grid.remove_via(vi); }
            }
        }
        for (ei, opt) in chosen.into_iter().enumerate() {
            if let Some((s, v)) = opt {
                let sids: Vec<usize> = s.iter().map(|&sg| grid.add_seg(sg)).collect();
                let vids: Vec<usize> = v.iter().map(|&vi| grid.add_via(vi)).collect();
                edge_routes[ei] = Some((s, v, sids, vids));
            }
        }
        eprintln!("After Phase 2.7 Warm-PF ({:.1}s): best_clean={}/{} (was {})", t_wr.elapsed().as_secs_f64(), best_wr_clean, n_edges, clean_before);
    }

    // Final cleanup: worst-first single-side eviction (never rips BOTH sides of a pair!) + clean re-route with full budget.
    let mut failed = 0usize;
    if conflict_cnt > 0 {
        h2d_cache.clear();
        loop {
            let mut worst: Option<(usize, usize)> = None;
            for ei in 0..all_edges.len() {
                if let Some((ref segs, ref vias, _, _)) = edge_routes[ei] {
                    let nid = all_edges[ei].0;
                    let mut cc = 0usize;
                    for sg in segs { cc += grid.seg_all_conflicts(sg).len(); }
                    for v in vias { cc += grid.via_step_clear(v.x, v.y, nid, v.dia, v.drill, v.clr).len(); }
                    if cc > 0 && worst.map_or(true, |(_, bc)| cc > bc) {
                        worst = Some((ei, cc));
                    }
                }
            }
            let Some((wei, _)) = worst else { break; };
            if let Some((_os, _ov, osids, ovids)) = edge_routes[wei].take() {
                for si in osids { grid.remove_seg(si); }
                for vi in ovids { grid.remove_via(vi); }
            }
        }
        for ei in 0..all_edges.len() {
            if edge_routes[ei].is_some() { continue; }
            let (nid, ia, ib, _) = all_edges[ei];
            let net = &nets[&nid];
            let plist = &ports_by_net[&nid];
            stamp_id += 8;
            let fc_res = route_edge(
                &grid, net, &plist[ia], &plist[ib], false, 9999, 900_000, ei, &mut g_score, &mut parent, &mut seen, stamp_id, &mut h2d_cache, true
            ).or_else(|| {
                stamp_id += 8;
                route_edge(&grid, net, &plist[ib], &plist[ia], false, 9999, 900_000, ei, &mut g_score, &mut parent, &mut seen, stamp_id, &mut h2d_cache, true)
            });
            if let Some((segs, vias)) = fc_res {
                let sids: Vec<usize> = segs.iter().map(|&s| grid.add_seg(s)).collect();
                let vids: Vec<usize> = vias.iter().map(|&v| grid.add_via(v)).collect();
                edge_routes[ei] = Some((segs, vias, sids, vids));
            } else {
                eprintln!("  CLEAN_FAIL {} ({},{},{})->({},{},{})", net.name, plist[ia].gx, plist[ia].gy, plist[ia].layer, plist[ib].gx, plist[ib].gy, plist[ib].layer);
                failed += 1;
            }
        }
        eprintln!("Final clean pass: {} failed edges remaining", failed);
    }

    // ── Stage 2: 100% Monotone GND PLANETAP (clean dogbone + 1..6-blocker local nudge into unbroken In1+In4 GND!) ──
    let mut gnd_routes: Vec<Option<(u32, Vec<Seg>, Vec<Via>)>> = vec![None; gnd_tap_edges.len()];
    if !gnd_tap_edges.is_empty() {
        let t_g2 = std::time::Instant::now();
        let base_g = all_edges.len();
        let mut g_direct = 0usize;
        let mut g_nudge = 0usize;
        // Sort power-plane taps first (lower net_id), then GND taps (net_id=999)
        gnd_tap_edges.sort_by_key(|&(gnid, _, _)| gnid);
        // Warm-restore any still-conflict-free prior GND taps when running post-zone finish pass!
        for (gi, opt) in prev_gnd_loaded.into_iter().enumerate() {
            if gi < gnd_routes.len() {
                if let Some((gs, gv)) = opt {
                    let gnid = gnd_tap_edges[gi].0;
                    let gsi: Vec<usize> = gs.iter().map(|&s| grid.add_seg(s)).collect();
                    let gvi: Vec<usize> = gv.iter().map(|&v| grid.add_via(v)).collect();
                    let tmp = Some((gs, gv, gsi, gvi));
                    if !edge_conflicts(&grid, &tmp, gnid) {
                        let (gs2, gv2, _, _) = tmp.unwrap();
                        gnd_routes[gi] = Some((gnid, gs2, gv2));
                        g_direct += 1;
                    } else if let Some((_, _, si, vi)) = tmp {
                        for s in si { grid.remove_seg(s); }
                        for v in vi { grid.remove_via(v); }
                    }
                }
            }
        }
        // Pass 2A: three sweeps of instant zero-ripup clean dogbone + 0-via sibling daisy-chain taps!
        for sw in 0..3 {
            let cap_a = if sw == 0 { 28_000 } else { 85_000 };
            for (gi, &(gnid, gia, gib)) in gnd_tap_edges.iter().enumerate() {
                if gnd_routes[gi].is_some() { continue; }
                let gnet = &nets[&gnid];
                let gpl = &ports_by_net[&gnid];
                stamp_id += 8;
                if let Some((gs, gv)) = route_edge(&grid, gnet, &gpl[gia], &gpl[gib], false, 0, cap_a, base_g + gi, &mut g_score, &mut parent, &mut seen, stamp_id, &mut h2d_cache, false) {
                    for &s in &gs { grid.add_seg(s); }
                    for &v in &gv { grid.add_via(v); }
                    gnd_routes[gi] = Some((gnid, gs, gv));
                    g_direct += 1;
                }
            }
        }
        // Pass 2B: monotone mini-LMPF for any caged power/GND pad (asks 1..24 blocking traces to step 0.066mm aside; 100% rollback if any fail!)
        for g_round in 0..5usize {
            let g_pres = match g_round { 0 => 6500, 1 => 2600, 2 => 1050, 3 => 420, _ => 165 };
            for (gi, &(gnid, gia, gib)) in gnd_tap_edges.iter().enumerate() {
                if gnd_routes[gi].is_some() || t_g2.elapsed().as_secs_f64() > 45.0 { continue; }
                let gnet = &nets[&gnid];
                let gpl = &ports_by_net[&gnid];
                stamp_id += 8;
                // Re-try clean first (an earlier Pass 2B via/strap may now be reachable!)
                if let Some((gs, gv)) = route_edge(&grid, gnet, &gpl[gia], &gpl[gib], false, 0, 85_000, base_g + gi, &mut g_score, &mut parent, &mut seen, stamp_id, &mut h2d_cache, false) {
                    for &s in &gs { grid.add_seg(s); }
                    for &v in &gv { grid.add_via(v); }
                    gnd_routes[gi] = Some((gnid, gs, gv));
                    g_direct += 1;
                    continue;
                }
                stamp_id += 8;
                let Some((cs, cv)) = route_edge(&grid, gnet, &gpl[gia], &gpl[gib], true, g_pres, 65_000, base_g + gi, &mut g_score, &mut parent, &mut seen, stamp_id, &mut h2d_cache, false) else { continue; };
                let mut bset: Vec<usize> = Vec::new();
                let mut bad = false;
                for sg in &cs {
                    for c in grid.seg_all_conflicts(sg) {
                        if c >= base_g || nets[&all_edges[c].0].is_rf || edge_routes[c].is_none() { bad = true; break; }
                        if !bset.contains(&c) { bset.push(c); }
                    }
                    if bad { break; }
                }
                if !bad {
                    for v in &cv {
                        for c in grid.via_step_clear(v.x, v.y, gnid, v.dia, v.drill, v.clr) {
                            if c >= base_g || nets[&all_edges[c].0].is_rf || edge_routes[c].is_none() { bad = true; break; }
                            if !bset.contains(&c) { bset.push(c); }
                        }
                        if bad { break; }
                    }
                }
                if bad || bset.len() > 14 { continue; }
                let mut saved_b: Vec<(usize, Vec<Seg>, Vec<Via>)> = Vec::new();
                for &bi in &bset {
                    if let Some((bs, bv, bsids, bvids)) = edge_routes[bi].take() {
                        for si in bsids { grid.remove_seg(si); }
                        for vi in bvids { grid.remove_via(vi); }
                        saved_b.push((bi, bs, bv));
                    }
                }
                let gsids: Vec<usize> = cs.iter().map(|&s| grid.add_seg(s)).collect();
                let gvids: Vec<usize> = cv.iter().map(|&v| grid.add_via(v)).collect();
                // Try direct clean re-route of every blocker in bset (fast & 100% monotone!)
                let mut all_bok = true;
                let mut placed_b: Vec<usize> = Vec::new();
                for &(bi, _, _) in &saved_b {
                    let (bnid, bia, bib, _) = all_edges[bi];
                    let bnet = &nets[&bnid];
                    let bpl = &ports_by_net[&bnid];
                    stamp_id += 8;
                    if let Some((ns, nv)) = route_edge(&grid, bnet, &bpl[bia], &bpl[bib], false, 0, 160_000, bi, &mut g_score, &mut parent, &mut seen, stamp_id, &mut h2d_cache, false)
                        .or_else(|| { stamp_id += 8; route_edge(&grid, bnet, &bpl[bib], &bpl[bia], false, 0, 160_000, bi, &mut g_score, &mut parent, &mut seen, stamp_id, &mut h2d_cache, false) })
                    {
                        let nsids: Vec<usize> = ns.iter().map(|&s| grid.add_seg(s)).collect();
                        let nvids: Vec<usize> = nv.iter().map(|&v| grid.add_via(v)).collect();
                        edge_routes[bi] = Some((ns, nv, nsids, nvids));
                        placed_b.push(bi);
                    } else {
                        all_bok = false;
                        break;
                    }
                }
                if all_bok {
                    gnd_routes[gi] = Some((gnid, cs, cv));
                    g_nudge += 1;
                } else {
                    // If 1-level clean nudge failed, run 10-iter 2-level monotone cluster mini-PF (displaced blocker nudges its neighbor!)
                    for bi in placed_b.drain(..) {
                        if let Some((_, _, sids, vids)) = edge_routes[bi].take() {
                            for si in sids { grid.remove_seg(si); }
                            for vi in vids { grid.remove_via(vi); }
                        }
                    }
                    let mut g_act: Vec<usize> = saved_b.iter().map(|&(bi, _, _)| bi).collect();
                    let mut g_lh: Vec<(usize, u16)> = Vec::new();
                    let mut g_conv = false;
                    if g_round >= 1 && g_act.len() <= 24 {
                        let tg_e = std::time::Instant::now();
                        for git in 1..=28usize {
                            if tg_e.elapsed().as_secs_f64() > 6.5 { break; }
                            let gconf: Vec<usize> = g_act.iter().copied()
                                .filter(|&ci| edge_routes[ci].is_none() || edge_conflicts(&grid, &edge_routes[ci], all_edges[ci].0))
                                .collect();
                            if gconf.is_empty() { g_conv = true; break; }
                            let gpr = 260 + (git as i32) * 340;
                            for &ci in &gconf {
                                if edge_routes[ci].is_some() && !edge_conflicts(&grid, &edge_routes[ci], all_edges[ci].0) { continue; }
                                if let Some((ref ss, ref vv, _, _)) = edge_routes[ci] {
                                    for sg in ss {
                                        if !grid.seg_all_conflicts(sg).is_empty() {
                                            let stp = (sg.x2 - sg.x1).abs().max((sg.y2 - sg.y1).abs()).max(1);
                                            for k in 0..=stp {
                                                let nn = idx(sg.layer, sg.x1 + (sg.x2 - sg.x1) * k / stp, sg.y1 + (sg.y2 - sg.y1) * k / stp);
                                                grid.hist[nn] = grid.hist[nn].saturating_add(80);
                                                g_lh.push((nn, 80));
                                            }
                                        }
                                    }
                                    for v in vv {
                                        if !grid.via_step_clear(v.x, v.y, all_edges[ci].0, v.dia, v.drill, v.clr).is_empty() {
                                            for vl in 0..NL {
                                                let nn = idx(vl, v.x, v.y);
                                                grid.hist[nn] = grid.hist[nn].saturating_add(80);
                                                g_lh.push((nn, 80));
                                            }
                                        }
                                    }
                                }
                                if let Some((os, ov, sids, vids)) = edge_routes[ci].take() {
                                    for si in sids { grid.remove_seg(si); }
                                    for vi in vids { grid.remove_via(vi); }
                                    if !saved_b.iter().any(|&(id, _, _)| id == ci) { saved_b.push((ci, os, ov)); }
                                }
                                let (cnid, cia, cib, _) = all_edges[ci];
                                let cnet = &nets[&cnid];
                                let cpl = &ports_by_net[&cnid];
                                stamp_id += 8;
                                if let Some((cs1, cv1)) = route_edge(&grid, cnet, &cpl[cia], &cpl[cib], false, 0, 110_000, ci, &mut g_score, &mut parent, &mut seen, stamp_id, &mut h2d_cache, false)
                                    .or_else(|| { stamp_id += 8; route_edge(&grid, cnet, &cpl[cib], &cpl[cia], false, 0, 110_000, ci, &mut g_score, &mut parent, &mut seen, stamp_id, &mut h2d_cache, false) })
                                {
                                    let nsids: Vec<usize> = cs1.iter().map(|&s| grid.add_seg(s)).collect();
                                    let nvids: Vec<usize> = cv1.iter().map(|&v| grid.add_via(v)).collect();
                                    edge_routes[ci] = Some((cs1, cv1, nsids, nvids));
                                    continue;
                                }
                                if git == 10 { continue; }
                                stamp_id += 8;
                                if let Some((ns, nv)) = route_edge(&grid, cnet, &cpl[cia], &cpl[cib], true, gpr, 110_000, ci, &mut g_score, &mut parent, &mut seen, stamp_id, &mut h2d_cache, false) {
                                    let mut b_ex = false;
                                    let mut nc = Vec::new();
                                    for sg in &ns {
                                        for c in grid.seg_all_conflicts(sg) {
                                            if c >= base_g || nets[&all_edges[c].0].is_rf || edge_routes[c].is_none() { b_ex = true; break; }
                                            if !g_act.contains(&c) && !nc.contains(&c) {
                                                if g_act.len() + nc.len() >= 24 { b_ex = true; break; }
                                                nc.push(c);
                                            }
                                        }
                                        if b_ex { break; }
                                    }
                                    if !b_ex {
                                        for v in &nv {
                                            for c in grid.via_step_clear(v.x, v.y, cnid, v.dia, v.drill, v.clr) {
                                                if c >= base_g || nets[&all_edges[c].0].is_rf || edge_routes[c].is_none() { b_ex = true; break; }
                                                if !g_act.contains(&c) && !nc.contains(&c) {
                                                    if g_act.len() + nc.len() >= 24 { b_ex = true; break; }
                                                    nc.push(c);
                                                }
                                            }
                                            if b_ex { break; }
                                        }
                                    }
                                    if !b_ex {
                                        for c in nc { g_act.push(c); }
                                        let nsids: Vec<usize> = ns.iter().map(|&s| grid.add_seg(s)).collect();
                                        let nvids: Vec<usize> = nv.iter().map(|&v| grid.add_via(v)).collect();
                                        edge_routes[ci] = Some((ns, nv, nsids, nvids));
                                    }
                                }
                            }
                            if g_act.iter().all(|&ci| edge_routes[ci].is_some() && !edge_conflicts(&grid, &edge_routes[ci], all_edges[ci].0)) {
                                g_conv = true;
                                break;
                            }
                        }
                    }
                    for (nn, d) in g_lh { grid.hist[nn] = grid.hist[nn].saturating_sub(d); }
                    if g_conv {
                        gnd_routes[gi] = Some((gnid, cs, cv));
                        g_nudge += 1;
                    } else {
                        for &(bi, _, _) in &saved_b {
                            if let Some((_, _, sids, vids)) = edge_routes[bi].take() {
                                for si in sids { grid.remove_seg(si); }
                                for vi in vids { grid.remove_via(vi); }
                            }
                        }
                        for si in gsids { grid.remove_seg(si); }
                        for vi in gvids { grid.remove_via(vi); }
                        for (bi, bs, bv) in saved_b {
                            let sids: Vec<usize> = bs.iter().map(|&s| grid.add_seg(s)).collect();
                            let vids: Vec<usize> = bv.iter().map(|&v| grid.add_via(v)).collect();
                            edge_routes[bi] = Some((bs, bv, sids, vids));
                        }
                    }
                }
            }
        }
        // Pass 2C: 96-core parallel 100% monotone PAR-GND cluster solver (0 signal regression, commits all disjoint GND tap wins per wave!)
        {
            let mw_g = std::thread::available_parallelism().map(|n| n.get().min(96)).unwrap_or(16);
            let g_seeds: [i32; 12] = [95, 220, 480, 950, 1800, 3600, 60, 150, 340, 720, 1350, 2600];
            let mut g_stale = 0usize;
            let t_pgnd = std::time::Instant::now();
            for grd in 0..24usize {
                if finish_extra.is_some() && t_pgnd.elapsed().as_secs_f64() > 75.0 { break; }
                // Quick clean sweep first (newly placed GND vias unlock adjacent sibling straps for 0 vias!)
                let mut sw_gain = 0usize;
                for (gi, &(gnid, gia, gib)) in gnd_tap_edges.iter().enumerate() {
                    if gnd_routes[gi].is_some() { continue; }
                    stamp_id += 8;
                    if let Some((gs, gv)) = route_edge(&grid, &nets[&gnid], &ports_by_net[&gnid][gia], &ports_by_net[&gnid][gib], false, 0, 95_000, base_g + gi, &mut g_score, &mut parent, &mut seen, stamp_id, &mut h2d_cache, false) {
                        for &s in &gs { grid.add_seg(s); }
                        for &v in &gv { grid.add_via(v); }
                        gnd_routes[gi] = Some((gnid, gs, gv));
                        g_direct += 1;
                        sw_gain += 1;
                    }
                }
                let rem_g: Vec<usize> = (0..gnd_tap_edges.len()).filter(|&gi| gnd_routes[gi].is_none()).collect();
                let g2_secs: f64 = env::var("CHARM_G2_SECS").ok().and_then(|v| v.parse().ok()).unwrap_or(110.0);
                if rem_g.is_empty() || t_g2.elapsed().as_secs_f64() > g2_secs { break; }
                let rec_g = (mw_g / rem_g.len().max(1)).max(2).min(32);
                let mut gjobs: Vec<(usize, usize, i32, i32, u16, usize)> = Vec::new();
                for &gi in &rem_g {
                    for r in 0..rec_g {
                        let ps = g_seeds[(grd * 3 + r * 5 + gi) % g_seeds.len()];
                        let pb = match (r + grd) & 3 { 0 => 45, 1 => 110, 2 => 240, _ => 480 };
                        let hi: u16 = match (r + grd) % 3 { 0 => 26, 1 => 52, _ => 88 };
                        gjobs.push((gjobs.len(), gi, ps, pb, hi, r + grd * 3));
                    }
                }
                let rsnap_g: Vec<Option<(Vec<Seg>, Vec<Via>)>> = edge_routes.iter()
                    .map(|o| o.as_ref().map(|(s, v, _, _)| (s.clone(), v.clone()))).collect();
                let svsnap_g: Vec<(Vec<usize>, Vec<usize>)> = edge_routes.iter()
                    .map(|o| o.as_ref().map(|(_, _, si, vi)| (si.clone(), vi.clone())).unwrap_or_default()).collect();
                let gref = &grid; let eref = &all_edges; let nref = &nets; let pref = &ports_by_net;
                let gteref = &gnd_tap_edges; let rsref = &rsnap_g; let svsref = &svsnap_g;
                let te_g = if g_stale >= 2 || grd >= 12 { 30.0f64 } else if g_stale >= 1 || grd >= 7 || rem_g.len() <= 14 { 18.0f64 } else { 9.5f64 };
                let max_git = if g_stale >= 2 || grd >= 12 { 145usize } else { 95usize };
                let won_g: Vec<std::sync::atomic::AtomicBool> = (0..gnd_tap_edges.len()).map(|_| std::sync::atomic::AtomicBool::new(false)).collect();
                let wong_ref = &won_g;
                type GWin = (usize, usize, Vec<Seg>, Vec<Via>, Vec<(usize, Vec<Seg>, Vec<Via>)>);
                let mut gwins: Vec<GWin> = Vec::new();
                for chunk in gjobs.chunks(mw_g) {
                    let cwins: Vec<Option<GWin>> = std::thread::scope(|scope| {
                        let hs: Vec<_> = chunk.iter().copied().map(|(jid, gi, ps, pb, hi, fl)| {
                            scope.spawn(move || -> Option<GWin> {
                                let te = std::time::Instant::now();
                                let mut lg = gref.clone();
                                lg.hist.fill(0); lg.via_hist.fill(0);
                                let mut lgs = vec![i32::MAX; NL * NXY];
                                let mut lpa = vec![-1i32; NL * NXY];
                                let mut lsn = vec![0u32; NL * NXY];
                                let mut lh2: HashMap<(u16, usize), Vec<i32>> = HashMap::new();
                                let mut lst: u32 = 16;
                                let (gnid, gia, gib) = gteref[gi];
                                let gnet = &nref[&gnid];
                                let gpl = &pref[&gnid];
                                let gei = base_g + gi;
                                if fl >= 1 {
                                    let salt = (fl as u64).wrapping_mul(0x9E37_79B9_7F4A_7C15) ^ (jid as u64);
                                    for ty in 0..((NY + 7) / 8) {
                                        for tx in 0..((NX + 7) / 8) {
                                            let v = ((salt.wrapping_add((ty as u64) * 131 + tx as u64).wrapping_mul(0x94D0_49BB_1331_11EB) >> 52) as u16) % 28;
                                            if v == 0 { continue; }
                                            for gy in (ty*8)..((ty*8+8).min(NY)) {
                                                let b0 = gpl[gia].layer * NXY + gy * NX;
                                                for gx in (tx*8)..((tx*8+8).min(NX)) { lg.hist[b0 + gx] = v; }
                                            }
                                        }
                                    }
                                }
                                let (ss, sv) = route_edge(&lg, gnet, &gpl[gia], &gpl[gib], true, ps, 95_000, gei, &mut lgs, &mut lpa, &mut lsn, lst, &mut lh2, false)?;
                                lg.hist.fill(0);
                                let mut act: Vec<usize> = vec![gei];
                                let mut lr: HashMap<usize, Option<(Vec<Seg>, Vec<Via>, Vec<usize>, Vec<usize>)>> = HashMap::new();
                                for sg in &ss {
                                    for c in lg.seg_all_conflicts(sg) {
                                        if c >= base_g || rsref[c].is_none() { return None; }
                                        if !act.contains(&c) { act.push(c); }
                                    }
                                }
                                for v in &sv {
                                    for c in lg.via_step_clear(v.x, v.y, gnid, v.dia, v.drill, v.clr) {
                                        if c >= base_g || rsref[c].is_none() { return None; }
                                        if !act.contains(&c) { act.push(c); }
                                    }
                                }
                                if act.len() > 140 { return None; }
                                for &ci in &act[1..] {
                                    if let Some((ref os, ref ov)) = rsref[ci] {
                                        let (ref si, ref vi) = svsref[ci];
                                        lr.insert(ci, Some((os.clone(), ov.clone(), si.clone(), vi.clone())));
                                    }
                                }
                                let s0: Vec<usize> = ss.iter().map(|&s| lg.add_seg(s)).collect();
                                let v0: Vec<usize> = sv.iter().map(|&v| lg.add_via(v)).collect();
                                lr.insert(gei, Some((ss, sv, s0, v0)));
                                let mut ok = false;
                                for it2 in 1..=max_git {
                                    if wong_ref[gi].load(std::sync::atomic::Ordering::Relaxed) || te.elapsed().as_secs_f64() > te_g { break; }
                                    let mut cf: Vec<usize> = act.iter().copied().filter(|&ci| {
                                        let cn = if ci == gei { gnid } else { eref[ci].0 };
                                        match lr.get(&ci) { Some(o) if o.is_some() => edge_conflicts(&lg, o, cn), _ => true }
                                    }).collect();
                                    if cf.is_empty() { wong_ref[gi].store(true, std::sync::atomic::Ordering::Relaxed); ok = true; break; }
                                    let cfl_n = cf.len();
                                    if cfl_n > 1 { cf.rotate_left((it2 * (1 + (fl % 5))) % cfl_n); }
                                    let pr2 = ((pb as f64) * 1.115_f64.powi(it2 as i32)).round().min(9600.0) as i32;
                                    for &ci in &cf {
                                        if wong_ref[gi].load(std::sync::atomic::Ordering::Relaxed) || te.elapsed().as_secs_f64() > te_g { break; }
                                        let (cn, cia, cib) = if ci == gei { (gnid, gia, gib) } else { (eref[ci].0, eref[ci].1, eref[ci].2) };
                                        if let Some(o) = lr.get(&ci) { if o.is_some() && !edge_conflicts(&lg, o, cn) { continue; } }
                                        if let Some(Some((ref sgs, ref vis, _, _))) = lr.get(&ci) {
                                            let sc = sgs.clone(); let vc = vis.clone();
                                            for sg in &sc {
                                                if !lg.seg_all_conflicts(sg).is_empty() {
                                                    let stp = (sg.x2 - sg.x1).abs().max((sg.y2 - sg.y1).abs()).max(1);
                                                    for k in 0..=stp {
                                                        let gx = sg.x1 + (sg.x2 - sg.x1) * k / stp;
                                                        let gy = sg.y1 + (sg.y2 - sg.y1) * k / stp;
                                                        lg.hist[idx(sg.layer, gx, gy)] = lg.hist[idx(sg.layer, gx, gy)].saturating_add(hi);
                                                    }
                                                }
                                            }
                                            for v in &vc {
                                                if !lg.via_step_clear(v.x, v.y, cn, v.dia, v.drill, v.clr).is_empty() {
                                                    for dyh in -2i32..=2 { for dxh in -2i32..=2 {
                                                        let hx = v.x + dxh; let hy = v.y + dyh;
                                                        if hx >= 0 && hx < NX as i32 && hy >= 0 && hy < NY as i32 {
                                                            for vl in 0..NL { lg.hist[idx(vl, hx, hy)] = lg.hist[idx(vl, hx, hy)].saturating_add(hi); }
                                                            lg.via_hist[xy_idx(hx, hy)] = lg.via_hist[xy_idx(hx, hy)].saturating_add(2);
                                                        }
                                                    }}
                                                }
                                            }
                                        }
                                        let prev = if let Some(Some((os, ov, si, vi))) = lr.insert(ci, None) {
                                            for s in si { lg.remove_seg(s); }
                                            for v in vi { lg.remove_via(v); }
                                            Some((os, ov))
                                        } else { None };
                                        let cnet = &nref[&cn]; let cpl = &pref[&cn];
                                        let rev = ci != gei && ((it2 + fl) & 1) == 1 && cpl[cib].layer != 99;
                                        let (qa, qb) = if !rev { (&cpl[cia], &cpl[cib]) } else { (&cpl[cib], &cpl[cia]) };
                                        let exp_c = if ci == gei { 95_000 } else { 220_000 };
                                        lst += 8;
                                        let got = route_edge(&lg, cnet, qa, qb, true, pr2, exp_c, ci, &mut lgs, &mut lpa, &mut lsn, lst, &mut lh2, it2 >= 6)
                                            .or_else(|| if cpl[cib].layer != 99 { lst += 8; route_edge(&lg, cnet, qb, qa, true, pr2, exp_c, ci, &mut lgs, &mut lpa, &mut lsn, lst, &mut lh2, it2 >= 6) } else { None });
                                        if let Some((ns, nv)) = got {
                                            let mut badx = false; let mut nc: Vec<usize> = Vec::new();
                                            for sg in &ns {
                                                for c in lg.seg_all_conflicts(sg) {
                                                    if c >= base_g { badx = true; break; }
                                                    if !act.contains(&c) {
                                                        if rsref[c].is_none() || act.len() + nc.len() >= 140 { badx = true; break; }
                                                        if !nc.contains(&c) { nc.push(c); }
                                                    }
                                                }
                                                if badx { break; }
                                            }
                                            if !badx {
                                                for v in &nv {
                                                    for c in lg.via_step_clear(v.x, v.y, cn, v.dia, v.drill, v.clr) {
                                                        if c >= base_g { badx = true; break; }
                                                        if !act.contains(&c) {
                                                            if rsref[c].is_none() || act.len() + nc.len() >= 140 { badx = true; break; }
                                                            if !nc.contains(&c) { nc.push(c); }
                                                        }
                                                    }
                                                    if badx { break; }
                                                }
                                            }
                                            if !badx {
                                                for c in nc {
                                                    act.push(c);
                                                    if let Some((ref os, ref ov)) = rsref[c] {
                                                        let (ref si, ref vi) = svsref[c];
                                                        lr.insert(c, Some((os.clone(), ov.clone(), si.clone(), vi.clone())));
                                                    }
                                                }
                                                let s1: Vec<usize> = ns.iter().map(|&s| lg.add_seg(s)).collect();
                                                let v1: Vec<usize> = nv.iter().map(|&v| lg.add_via(v)).collect();
                                                lr.insert(ci, Some((ns, nv, s1, v1)));
                                                continue;
                                            }
                                        }
                                        if let Some((os, ov)) = prev {
                                            let s1: Vec<usize> = os.iter().map(|&s| lg.add_seg(s)).collect();
                                            let v1: Vec<usize> = ov.iter().map(|&v| lg.add_via(v)).collect();
                                            lr.insert(ci, Some((os, ov, s1, v1)));
                                        }
                                    }
                                }
                                if !ok { return None; }
                                for &ci in &act {
                                    let cn = if ci == gei { gnid } else { eref[ci].0 };
                                    if !matches!(lr.get(&ci), Some(o) if o.is_some() && !edge_conflicts(&lg, o, cn)) { return None; }
                                }
                                let (gs, gv, _, _) = lr.remove(&gei).unwrap().unwrap();
                                let spatch: Vec<(usize, Vec<Seg>, Vec<Via>)> = act[1..].iter().map(|&ci| {
                                    let (s, v, _, _) = lr.remove(&ci).unwrap().unwrap();
                                    (ci, s, v)
                                }).collect();
                                Some((jid, gi, gs, gv, spatch))
                            })
                        }).collect();
                        hs.into_iter().map(|h| h.join().ok().flatten()).collect()
                    });
                    for w in cwins.into_iter().flatten() { gwins.push(w); }
                }
                gwins.sort_by_key(|w| (w.4.len(), w.0));
                let mut touched: Vec<bool> = vec![false; base_g];
                let mut com_g = 0usize;
                for (_, gi, gs, gv, spatch) in gwins {
                    if gnd_routes[gi].is_some() || spatch.iter().any(|&(ci, _, _)| touched[ci]) { continue; }
                    let mut bak: Vec<(usize, Option<(Vec<Seg>, Vec<Via>)>)> = Vec::new();
                    for &(ci, _, _) in &spatch {
                        let pr = edge_routes[ci].take().map(|(os, ov, si, vi)| {
                            for s in si { grid.remove_seg(s); }
                            for v in vi { grid.remove_via(v); }
                            (os, ov)
                        });
                        bak.push((ci, pr));
                    }
                    let mut ns_vec: Vec<(usize, Vec<usize>, Vec<usize>)> = Vec::new();
                    for (ci, ns, nv) in spatch {
                        let si: Vec<usize> = ns.iter().map(|&s| grid.add_seg(s)).collect();
                        let vi: Vec<usize> = nv.iter().map(|&v| grid.add_via(v)).collect();
                        ns_vec.push((ci, si.clone(), vi.clone()));
                        edge_routes[ci] = Some((ns, nv, si, vi));
                    }
                    let gsi: Vec<usize> = gs.iter().map(|&s| grid.add_seg(s)).collect();
                    let gvi: Vec<usize> = gv.iter().map(|&v| grid.add_via(v)).collect();
                    let gnid = gnd_tap_edges[gi].0;
                    let g_tmp = Some((gs, gv, gsi.clone(), gvi.clone()));
                    let valid = !edge_conflicts(&grid, &g_tmp, gnid)
                        && ns_vec.iter().all(|&(ci, _, _)| !edge_conflicts(&grid, &edge_routes[ci], all_edges[ci].0));
                    if valid {
                        for &(ci, _, _) in &ns_vec { touched[ci] = true; }
                        let (gs2, gv2, _, _) = g_tmp.unwrap();
                        gnd_routes[gi] = Some((gnid, gs2, gv2));
                        g_nudge += 1;
                        com_g += 1;
                    } else {
                        for s in gsi { grid.remove_seg(s); }
                        for v in gvi { grid.remove_via(v); }
                        for (ci, _, _) in ns_vec {
                            if let Some((_, _, si, vi)) = edge_routes[ci].take() {
                                for s in si { grid.remove_seg(s); }
                                for v in vi { grid.remove_via(v); }
                            }
                        }
                        for (ci, pr) in bak {
                            if let Some((os, ov)) = pr {
                                let si: Vec<usize> = os.iter().map(|&s| grid.add_seg(s)).collect();
                                let vi: Vec<usize> = ov.iter().map(|&v| grid.add_via(v)).collect();
                                edge_routes[ci] = Some((os, ov, si, vi));
                            }
                        }
                    }
                }
                let rem_now = gnd_routes.iter().filter(|x| x.is_none()).count();
                eprintln!("  PAR-GND[r{}]: +{} (sw={} par={}) -> rem={}/{}", grd, sw_gain + com_g, sw_gain, com_g, rem_now, gnd_tap_edges.len());
                if rem_now == 0 { break; }
                if sw_gain + com_g == 0 {
                    g_stale += 1;
                    if g_stale >= 3 { break; }
                } else {
                    g_stale = 0;
                }
            }
        }
        let g_tot = gnd_routes.iter().filter(|x| x.is_some()).count();
        eprintln!("Stage 2 GND PLANETAP ({:.1}s): {}/{} connected (direct={}, nudged={}, rem={})",
            t_g2.elapsed().as_secs_f64(), g_tot, gnd_tap_edges.len(), g_direct, g_nudge, gnd_tap_edges.len() - g_tot);
    }

    let out = File::create(&args[2]).expect("create output");
    let mut w = BufWriter::new(out);
    for (gi, gopt) in gnd_routes.iter().enumerate() {
        if let Some((gnid, gs, gv)) = gopt {
            writeln!(w, "#G\t{}", gi).unwrap();
            let gname = &nets[gnid].name;
            for s in gs {
                writeln!(w, "SEG\t{}\t{}\t{:.5}\t{:.5}\t{:.5}\t{:.5}\t{:.5}",
                    gname, s.layer, s.x1 as f64 / SCALE, s.y1 as f64 / SCALE, s.x2 as f64 / SCALE, s.y2 as f64 / SCALE, s.width).unwrap();
            }
            for v in gv {
                writeln!(w, "VIA\t{}\t{:.5}\t{:.5}\t{:.5}\t{:.5}",
                    gname, v.x as f64 / SCALE, v.y as f64 / SCALE, v.dia, v.drill).unwrap();
            }
        }
    }
    let mut emitted_vias: std::collections::HashSet<(u32, i32, i32)> = std::collections::HashSet::new();
    for v_opt in &grid.vias {
        if let Some(pv) = v_opt {
            if pv.fixed { emitted_vias.insert((pv.net_id, pv.x, pv.y)); }
        }
    }
    for (ei, route) in edge_routes.iter().enumerate() {
        let (nid, eia, eib, _) = all_edges[ei];
        let net = &nets[&nid];
        if let Some((segs, vias, _, _)) = route {
            writeln!(w, "#E\t{}\t{}\t{}", ei, eia, eib).unwrap();
            for s in segs {
                writeln!(w, "SEG\t{}\t{}\t{:.5}\t{:.5}\t{:.5}\t{:.5}\t{:.5}",
                    net.name, s.layer,
                    s.x1 as f64 / SCALE, s.y1 as f64 / SCALE,
                    s.x2 as f64 / SCALE, s.y2 as f64 / SCALE, s.width).unwrap();
            }
            for v in vias {
                if emitted_vias.insert((nid, v.x, v.y)) {
                    writeln!(w, "VIA\t{}\t{:.5}\t{:.5}\t{:.5}\t{:.5}",
                        net.name, v.x as f64 / SCALE, v.y as f64 / SCALE, v.dia, v.drill).unwrap();
                }
            }
        }
    }
    w.flush().unwrap();
    eprintln!("Wrote {} ({} failed)", args[2], failed);
}
