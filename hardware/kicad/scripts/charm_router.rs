use std::cmp::Ordering;
use std::collections::{BTreeMap, BinaryHeap, HashMap};
use std::env;
use std::fs::File;
use std::io::{BufRead, BufReader, BufWriter, Write};

// Grid: 0.0667 mm resolution (15 units per mm) over 40.5 x 51.0 mm -> 640 x 800
const SCALE: f64 = 15.0;
const NX: usize = 640;
const NY: usize = 800;
const NXY: usize = NX * NY;
// Routing layers: 0=F.Cu, 1=In2.Cu, 2=In3.Cu, 3=In4.Cu, 4=B.Cu (In1.Cu reserved as solid GND plane)
const NL: usize = 5;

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
            let bx1 = (((p.x1 - 0.45) * 2.0).floor().max(0.0) as usize).min(107);
            let bx2 = (((p.x2 + 0.45) * 2.0).floor().max(0.0) as usize).min(107);
            let by1 = (((p.y1 - 0.45) * 2.0).floor().max(0.0) as usize).min(107);
            let by2 = (((p.y2 + 0.45) * 2.0).floor().max(0.0) as usize).min(107);
            for by in by1..=by2 {
                for bx in bx1..=bx2 {
                    pad_buckets[by * 108 + bx].push(pi);
                }
            }
            let gx1 = ((p.x1 - 0.38).floor().max(0.0) * SCALE) as i32;
            let gx2 = ((p.x2 + 0.38).ceil() * SCALE) as i32;
            let gy1 = ((p.y1 - 0.38).floor().max(0.0) * SCALE) as i32;
            let gy2 = ((p.y2 + 0.38).ceil() * SCALE) as i32;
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

    fn cell_clear_of_pads(&self, l: usize, gx: i32, gy: i32, net_id: u32, half_w: f64, clr: f64) -> bool {
        if half_w <= 0.050 && clr <= 0.095 && self.pad_ok_any[idx(l, gx, gy)] {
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
            // NPTH mechanical holes (net_id==0 && layer_mask==0x1F) require >= 0.175mm hole clearance
            let req = if p.net_id == 0 && p.layer_mask == 0x1F {
                half_w + 0.195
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
            if d < req - 0.002 {
                return false;
            }
        }
        true
    }

    fn via_clear_of_pads(&self, gx: i32, gy: i32, net_id: u32, via_r: f64, drill_r: f64, clr: f64) -> bool {
        if via_r <= 0.16 && drill_r <= 0.08 && clr <= 0.096 && self.via_pad_ok_any[xy_idx(gx, gy)] {
            return true;
        }
        let x = gx as f64 / SCALE;
        let y = gy as f64 / SCALE;
        let bx = (((x) * 2.0).floor().max(0.0) as usize).min(107);
        let by = (((y) * 2.0).floor().max(0.0) as usize).min(107);
        for &pi in &self.pad_buckets[by * 108 + bx] {
            let p = &self.pads[pi];
            if p.net_id == net_id {
                continue;
            }
            let req = (via_r + clr.max(p.clr)).max(drill_r + 0.195) + 0.005;
            if dist_pt_box(x, y, p.x1, p.y1, p.x2, p.y2) < req {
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
        if self.occ_fixed[ni_a] == 0 && self.occ_fixed[ni_b] == 0
            && self.via_occ_fixed[xyi_a] == 0 && self.via_occ_fixed[xyi_b] == 0 && self.via_occ_fixed[xyi_m] == 0
            && self.soft_cnt[ni_a] == 0 && self.soft_cnt[ni_b] == 0
            && self.via_soft_cnt[xyi_a] == 0 && self.via_soft_cnt[xyi_b] == 0 && self.via_soft_cnt[xyi_m] == 0
            && hw <= 0.055 && clr <= 0.096
        {
            return 0;
        }
        self.step_status(l, ax_g, ay_g, bx_g, by_g, net_id, hw, clr)
    }

    // Fast zero-allocation status: 0=clear, 1=soft_conflict, 2=fixed_blocked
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
        let mut soft = false; let mut crit = false;
        for &si in &self.seg_buckets[l * 108 * 108 + byi * 108 + bxi] {
            if let Some(s) = &self.segs[si] {
                if s.net_id == net_id { continue; }
                let req = hw + s.width * 0.5 + clr.max(s.clr) + 0.005;
                let d = dist_seg_seg(ax, ay, bx, by, s.x1 as f64 / SCALE, s.y1 as f64 / SCALE, s.x2 as f64 / SCALE, s.y2 as f64 / SCALE);
                if d < req {
                    if s.fixed { return 2; }
                    if self.rf_nets.contains(&s.net_id) { crit = true; }
                    soft = true;
                }
            }
        }
        for &vi in &self.via_buckets[byi * 108 + bxi] {
            if let Some(v) = &self.vias[vi] {
                if v.net_id == net_id || l < v.top_l || l > v.bot_l { continue; }
                let fix_m = if v.fixed { 0.008 } else { 0.005 };
                let req = (v.dia * 0.5 + hw + clr.max(v.clr)).max(v.drill * 0.5 + hw + 0.195) + fix_m;
                let d = dist_pt_seg(v.x as f64 / SCALE, v.y as f64 / SCALE, ax, ay, bx, by);
                if d < req {
                    if v.fixed { return 2; }
                    if self.rf_nets.contains(&v.net_id) { crit = true; }
                    soft = true;
                }
            }
        }
        if crit { 3 } else if soft { 1 } else { 0 }
    }

    #[inline]
    fn via_status_fast(&self, gx: i32, gy: i32, net_id: u32, dia: f64, drill: f64, clr: f64) -> u8 {
        let xyi = xy_idx(gx, gy);
        if self.via_occ_fixed[xyi] == 0 && (0..NL).all(|l| self.occ_fixed[idx(l, gx, gy)] == 0) && clr <= 0.096 {
            if self.via_soft_cnt[xyi] == 0 && (0..NL).all(|l| self.soft_cnt[idx(l, gx, gy)] == 0) {
                return 0;
            }
            if (0..NL).any(|l| self.soft_rf_cnt[idx(l, gx, gy)] > 0) { return 3; }
            if self.via_soft_cnt[xyi] > 0 { return 1; }
            for l in 0..NL {
                let ni = idx(l, gx, gy);
                if self.soft_cnt[ni] >= 2 || (self.soft_cnt[ni] == 1 && self.soft_net_xor[ni] != net_id) {
                    return 1;
                }
            }
            return 0;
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
        let mut soft = false; let mut crit = false;
        for l in 0..NL {
            if self.seg_near[idx(l, gx, gy)] == 0 { continue; }
            for &si in &self.seg_buckets[l * 108 * 108 + byi * 108 + bxi] {
                if let Some(s) = &self.segs[si] {
                    if s.net_id == net_id { continue; }
                    let pad_q = if s.fixed { 0.038 } else { 0.005 };
                    let req = (vr + s.width * 0.5 + clr.max(s.clr)).max(dr + s.width * 0.5 + 0.195) + pad_q;
                    let d = dist_pt_seg(vx, vy, s.x1 as f64 / SCALE, s.y1 as f64 / SCALE, s.x2 as f64 / SCALE, s.y2 as f64 / SCALE);
                    if d < req {
                        if s.fixed { return 2; }
                        if self.rf_nets.contains(&s.net_id) { crit = true; }
                        soft = true;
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
                        soft = true;
                    }
                    continue;
                }
                let req = (vr + v.dia * 0.5 + clr.max(v.clr)).max(dr + v.drill * 0.5 + 0.26) + 0.005;
                if d < req {
                    if v.fixed { return 2; }
                    if self.rf_nets.contains(&v.net_id) { crit = true; }
                    soft = true;
                }
            }
        }
        if crit { 3 } else if soft { 1 } else { 0 }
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
        if hw <= 0.055 && clr <= 0.096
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
                let pad_q = if s.fixed { 0.038 } else { 0.005 };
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
                let fix_m = if v.fixed { 0.008 } else { 0.005 };
                let req = (v.dia * 0.5 + hw + clr.max(v.clr)).max(v.drill * 0.5 + hw + 0.195) + fix_m;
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
                    let pad_q = if s.fixed { 0.038 } else { 0.005 };
                    let req = (vr + s.width * 0.5 + clr.max(s.clr)).max(dr + s.width * 0.5 + 0.185) + pad_q;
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
                let req = (vr + v.dia * 0.5 + clr.max(v.clr)).max(dr + v.drill * 0.5 + 0.26) + 0.005;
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
                    let pad_q = if s.fixed { 0.038 } else { 0.005 };
                    let req = (vr + s.width * 0.5 + clr.max(s.clr)).max(dr + s.width * 0.5 + 0.185) + pad_q;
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
                let req = (vr + v.dia * 0.5 + clr.max(v.clr)).max(dr + v.drill * 0.5 + 0.26) + 0.005;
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
                        let req = hw + os.width * 0.5 + s.clr.max(os.clr) + 0.005;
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
                        let req = (v.dia * 0.5 + hw + s.clr.max(v.clr)).max(v.drill * 0.5 + hw + 0.185) + 0.005;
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
            let occ_r = s.width * 0.5 + 0.055 + s.clr.max(0.092) + 0.048;
            let exact_r = s.width * 0.5 + 0.055 + s.clr.max(0.092) + 0.006;
            let gyf = gy as f64 / SCALE;
            let axf = s.x1 as f64 / SCALE; let ayf = s.y1 as f64 / SCALE;
            let bxf = s.x2 as f64 / SCALE; let byf = s.y2 as f64 / SCALE;
            for gx in lx1.clamp(0, NX as i32 - 1)..=lx2.clamp(0, NX as i32 - 1) {
                let ni = base + gx as usize;
                self.seg_near[ni] += 1;
                let d = dist_pt_seg(gx as f64 / SCALE, gyf, axf, ayf, bxf, byf);
                if d < occ_r {
                    if s.fixed { self.occ_fixed[ni] += 1; } else {
                        self.occ_soft[ni] += 1;
                        if d < exact_r { self.soft_cnt[ni] += 1; self.soft_net_xor[ni] ^= s.net_id; if self.rf_nets.contains(&s.net_id) { self.soft_rf_cnt[ni] += 1; } }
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
                let occ_r = s.width * 0.5 + 0.055 + s.clr.max(0.092) + 0.048;
                let exact_r = s.width * 0.5 + 0.055 + s.clr.max(0.092) + 0.006;
                let gyf = gy as f64 / SCALE;
                let axf = s.x1 as f64 / SCALE; let ayf = s.y1 as f64 / SCALE;
                let bxf = s.x2 as f64 / SCALE; let byf = s.y2 as f64 / SCALE;
                for gx in lx1.clamp(0, NX as i32 - 1)..=lx2.clamp(0, NX as i32 - 1) {
                    let ni = base + gx as usize;
                    self.seg_near[ni] -= 1;
                    let d = dist_pt_seg(gx as f64 / SCALE, gyf, axf, ayf, bxf, byf);
                    if d < occ_r {
                        if s.fixed { self.occ_fixed[ni] -= 1; } else {
                            self.occ_soft[ni] -= 1;
                            if d < exact_r { self.soft_cnt[ni] -= 1; self.soft_net_xor[ni] ^= s.net_id; if self.rf_nets.contains(&s.net_id) { self.soft_rf_cnt[ni] -= 1; } }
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
        for by in (((ym - 0.55) * 2.0).floor().max(0.0) as usize).min(107)..=(((ym + 0.55) * 2.0).floor().max(0.0) as usize).min(107) {
            for bx in (((xm - 0.55) * 2.0).floor().max(0.0) as usize).min(107)..=(((xm + 0.55) * 2.0).floor().max(0.0) as usize).min(107) {
                self.via_buckets[by * 108 + bx].push(vi);
            }
        }
        let gx1 = (v.x - 9).clamp(0, NX as i32 - 1);
        let gx2 = (v.x + 9).clamp(0, NX as i32 - 1);
        let gy1 = (v.y - 9).clamp(0, NY as i32 - 1);
        let gy2 = (v.y + 9).clamp(0, NY as i32 - 1);
        let v_r = (v.dia * 0.5 + 0.055 + v.clr.max(0.092)).max(v.drill * 0.5 + 0.055 + 0.195) + if v.fixed { 0.030 } else { 0.025 };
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
            for by in (((ym - 0.55) * 2.0).floor().max(0.0) as usize).min(107)..=(((ym + 0.55) * 2.0).floor().max(0.0) as usize).min(107) {
                for bx in (((xm - 0.55) * 2.0).floor().max(0.0) as usize).min(107)..=(((xm + 0.55) * 2.0).floor().max(0.0) as usize).min(107) {
                    self.via_buckets[by * 108 + bx].retain(|&id| id != vi);
                }
            }
            let gx1 = (v.x - 9).clamp(0, NX as i32 - 1);
            let gx2 = (v.x + 9).clamp(0, NX as i32 - 1);
            let gy1 = (v.y - 9).clamp(0, NY as i32 - 1);
            let gy2 = (v.y + 9).clamp(0, NY as i32 - 1);
            let v_r = (v.dia * 0.5 + 0.055 + v.clr.max(0.092)).max(v.drill * 0.5 + 0.055 + 0.195) + if v.fixed { 0.030 } else { 0.025 };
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
            if (grid.fp_keepout_mask[xyi] & (1u8 << l)) != 0 { continue; }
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
        let rf_no_via = net.is_rf && p.layer == 0 && other.layer == 0;
        if !rf_no_via && (reuse_via || (!grid.rf_keepout[xyi] && grid.board_ok[xyi] == 3 && (grid.fp_keepout_mask[xyi] & (1u8 << 5)) == 0 && grid.via_clear_of_pads(x, y, net.id, 0.15, 0.075, clr))) {
            let v_ok = if reuse_via { true } else if allow_congestion { grid.via_status(x, y, net.id, 0.30, 0.15, clr) != 2 } else { !grid.has_via_conflict(x, y, net.id, 0.30, 0.15, clr) };
            if v_ok {
                for nl in 0..NL {
                    if nl == l { continue; }
                    if (grid.fp_keepout_mask[xyi] & (1u8 << nl)) != 0 { continue; }
                    if !reuse_via && !grid.cell_clear_of_pads(nl, x, y, net.id, 0.15, clr) { continue; }
                    let nnode = idx(nl, x, y);
                    if seen[nnode] != stamp { seen[nnode] = stamp; q.push_back(nnode); }
                }
            }
        }
    }
    false
}

fn build_h2d(grid: &Grid, is_rf: bool, min_ok: u8, dst_gx: i32, dst_gy: i32, src_gx: i32, src_gy: i32, allow_congestion: bool, cong_penalty: i32, highway_only: bool) -> Vec<i32> {
    const CW: usize = 270;
    const CN: usize = CW * CW;
    let mut pass_geom = vec![false; CN];
    let mut cell_pen = vec![0i32; CN];
    let scx = ((dst_gx / 3) as usize).min(CW - 1);
    let scy = ((dst_gy / 3) as usize).min(CW - 1);
    let tcx = ((src_gx / 3) as usize).min(CW - 1);
    let tcy = ((src_gy / 3) as usize).min(CW - 1);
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
                            if (grid.fp_keepout_mask[i] & (1u8 << l)) == 0 {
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
    let mut heap = BinaryHeap::new();
    let start_node = idx(src.layer, src.gx, src.gy);
    let end_node = idx(dst.layer, dst.gx, dst.gy);
    if start_node == end_node {
        return Some((Vec::new(), Vec::new()));
    }

    let min_ok = if net.is_rf || net.is_power { 2 } else { 1 };
    let c_bucket = if !allow_congestion { 0u16 } else if cong_penalty < 100 { 1 } else if cong_penalty < 400 { 2 } else { 3 };
    let h2d_key = (
        (min_ok as u16)
            | (if net.is_rf { 4 } else { 0 })
            | (if allow_congestion { 8 } else { 0 })
            | (if highway_only { 16 } else { 0 })
            | (c_bucket << 5),
        ((dst.gy / 3).clamp(0, 269) as usize) * 270 + ((dst.gx / 3).clamp(0, 269) as usize),
    );
    let h2d = h2d_cache.entry(h2d_key).or_insert_with(|| {
        build_h2d(grid, net.is_rf, min_ok, dst.gx, dst.gy, src.gx, src.gy, allow_congestion, cong_penalty, highway_only)
    });
    let h_est = |x: i32, y: i32, l: usize| -> i32 {
        let dx = (x - dst.gx).abs();
        let dy = (y - dst.gy).abs();
        let diag = dx.min(dy);
        let straight = dx.max(dy) - diag;
        let oct = diag * 14 + straight * 10;
        let cx = ((x / 3) as usize).min(269);
        let cy = ((y / 3) as usize).min(269);
        let topo = (h2d[cy * 270 + cx] - 45).max(0);
        let base = if topo < 900_000 { oct.max(topo) } else { oct };
        let dl = if l == dst.layer { 0 } else { 35 };
        let w = if allow_congestion { 225 } else { 175 };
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
                    if (grid.fp_keepout_mask[xyi] & (1u8 << l)) != 0 { continue; }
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
                    && grid.via_clear_of_pads(x, y, net.id, 0.15, 0.075, clr)
                    && !grid.has_via_conflict(x, y, net.id, 0.30, 0.15, clr))
                {
                    for nl in 0..NL {
                        if nl == l || (grid.fp_keepout_mask[xyi] & (1u8 << nl)) != 0 { continue; }
                        if !reuse_v && !grid.cell_clear_of_pads(nl, x, y, net.id, 0.15, clr) { continue; }
                        let nnode = idx(nl, x, y);
                        if seen[nnode] != rev_stamp {
                            seen[nnode] = rev_stamp;
                            q.push_back(nnode);
                        }
                    }
                }
            }
            if cnt < 55 && !hit {
                eprintln!("FAIL_REV_BFS ei={} {}", edge_idx, net.name); return None;
            }
        }
    }

    if !allow_congestion {
        if !can_escape(grid, net, src, dst, false, seen, stamp_id + 3) { eprintln!("FAIL_ESC_SRC ei={} {}", edge_idx, net.name); return None; }
        if !can_escape(grid, net, dst, src, false, seen, stamp_id + 4) { eprintln!("FAIL_ESC_DST ei={} {}", edge_idx, net.name); return None; }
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
                            dia: 0.30,
                            drill: 0.15,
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

        let layer_penalty = if net.is_power {
            match l { 1 | 2 | 3 => 0, _ => 4 }
        } else if net.is_rf {
            if l == 0 { 0 } else if l == dst.layer || l == src.layer { 10 } else { 40 }
        } else {
            match l { 1 | 2 | 3 => 0, _ => 2 }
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
                        && (grid.fp_keepout_mask[mxy] & (1u8 << l)) == 0 && grid.seg_near[mn] == 0 && grid.via_near[mxy] == 0 && grid.pad_ok_any[mn];
                    let j_ok = grid.board_ok[jxy] >= min_ok_j && (!grid.rf_keepout[jxy] || (net.is_rf && (l == 0 || l == dst.layer || l == src.layer)))
                        && (grid.fp_keepout_mask[jxy] & (1u8 << l)) == 0 && grid.seg_near[jn] == 0 && grid.via_near[jxy] == 0 && grid.pad_ok_any[jn];
                    if m_ok && j_ok && grid.port_halo[mn] == 0 && grid.port_halo[jn] == 0 {
                        nx = jx;
                        ny = jy;
                        step_mult = 2;
                    }
                }
            }
            if nx < 4 || nx >= (NX as i32 - 4) || ny < 4 || ny >= (NY as i32 - 4) {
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
            if (grid.fp_keepout_mask[xyi] & (1u8 << l)) != 0 {
                continue;
            }
            let nnode = idx(l, nx, ny);
            let exit_p = (nx - src.gx).abs().max((ny - src.gy).abs()) <= 5 || (nx - dst.gx).abs().max((ny - dst.gy).abs()) <= 5;
            let p_hw = if exit_p && !net.is_rf && !net.is_diff { hw.min(0.047) } else { hw };
            if nnode != end_node && !grid.cell_clear_of_pads(l, nx, ny, net.id, p_hw, clr) {
                continue;
            }
            if nnode != end_node && node != start_node && ((nx - x).abs() > 0 && (ny - y).abs() > 0 || (nx - x).abs() == 2 || (ny - y).abs() == 2) {
                if !grid.point_clear_of_pads(l, (x + nx) as f64 / (2.0 * SCALE), (y + ny) as f64 / (2.0 * SCALE), net.id, p_hw, clr) {
                    continue;
                }
            }
            let (has_conf, hit_rf) = if allow_congestion {
                let st = grid.step_status_fast(l, x, y, nx, ny, net.id, p_hw, clr);
                if st == 2 || (!net.is_rf && st == 3) { continue; }
                (st >= 1, st == 3)
            } else {
                if grid.has_step_conflict(l, x, y, nx, ny, net.id, p_hw, clr) { continue; }
                (false, false)
            };
            let mut step = (base_step + layer_penalty) * step_mult;
            if l == 1 && dy != 0 { step += 8 * step_mult; }
            if l == 2 && dx != 0 { step += 12 * step_mult; }
            if l == 3 && dy != 0 { step += 8 * step_mult; }
            if l == 4 && dx != 0 { step += 5 * step_mult; }
            
            let near_own = (nx - src.gx).abs().max((ny - src.gy).abs()) <= 6 || (nx - dst.gx).abs().max((ny - dst.gy).abs()) <= 6;
            if !near_own && !allow_congestion {
                step += grid.port_halo[nnode] as i32;
            }
            if hit_rf { step += 1500; }
            if has_conf {
                step += cong_penalty + (grid.hist[nnode] as i32) * 4;
            } else if allow_congestion {
                step += (grid.hist[nnode] as i32) * 3;
            }

            let ng = g + step;
            if seen[nnode] == closed_stamp { continue; }
            if seen[nnode] != astar_stamp || ng < g_score[nnode] {
                seen[nnode] = astar_stamp;
                g_score[nnode] = ng;
                parent[nnode] = node as i32;
                heap.push(HeapItem {
                    f: ng + h_est(nx, ny, l),
                    g: ng,
                    node: nnode,
                });
            }
        }

        let xyi = xy_idx(x, y);
        let reuse_via = grid.has_same_net_via(x, y, net.id);
        let rf_no_via = net.is_rf && src.layer == 0 && dst.layer == 0;
        if !rf_no_via && (reuse_via || (!grid.rf_keepout[xyi]
            && grid.board_ok[xyi] == 3
            && (grid.fp_keepout_mask[xyi] & (1u8 << 5)) == 0
            && grid.via_clear_of_pads(x, y, net.id, 0.15, 0.075, clr)))
        {
            let (has_vconf, vhit_rf) = if reuse_via {
                (false, false)
            } else if allow_congestion {
                let vst = grid.via_status(x, y, net.id, 0.30, 0.15, clr);
                if vst == 2 || (!net.is_rf && vst == 3) { continue; }
                (vst >= 1, vst == 3)
            } else {
                if grid.has_via_conflict(x, y, net.id, 0.30, 0.15, clr) { continue; }
                (false, false)
            };
            // Prevent placing two vias on the same A* path closer than 0.42 mm (hole_to_hole >= 0.27 mm)
            if !reuse_via {
                let mut too_close_anc = false;
                let mut anc = node as i32;
                let mut hops = 0;
                while anc >= 0 && hops < 120 {
                    let p_anc = parent[anc as usize];
                    if p_anc < 0 { break; }
                    let al = (anc as usize) / NXY;
                    let pl = (p_anc as usize) / NXY;
                    if al != pl {
                        let arem = (anc as usize) % NXY;
                        let ax = (arem % NX) as i32;
                        let ay = (arem / NX) as i32;
                        let d2 = (x - ax) * (x - ax) + (y - ay) * (y - ay);
                        if d2 > 0 && d2 < 41 {
                            too_close_anc = true;
                            break;
                        }
                    }
                    anc = p_anc;
                    hops += 1;
                }
                if too_close_anc { continue; }
            }
            let in_neck_v = (x >= 648 && x <= 710 && y >= 390 && y <= 702) || (x >= 315 && x <= 372 && y >= 588 && y <= 723) || (x >= 325 && x <= 516 && y >= 740 && y <= 780) || (x >= 516 && x <= 654 && y >= 621 && y <= 653) || (x >= 292 && x <= 345 && y >= 40 && y <= 177);
            let mut vcost = if reuse_via { 4 } else { 32 + (if in_neck_v { 4500 } else { 0 }) + ((grid.via_hist[xyi] as i32) * 30).min(180) };
            if vhit_rf { vcost += 1500; }
            if has_vconf {
                vcost += cong_penalty * 3;
            }
            for nl in 0..NL {
                if nl == l { continue; }
                if (grid.fp_keepout_mask[xyi] & (1u8 << nl)) != 0 {
                    continue;
                }
                if !reuse_via && !grid.cell_clear_of_pads(nl, x, y, net.id, 0.15, clr) {
                    continue;
                }
                let nnode = idx(nl, x, y);
                let ng = g + vcost;
                if seen[nnode] == closed_stamp { continue; }
            if seen[nnode] != astar_stamp || ng < g_score[nnode] {
                    seen[nnode] = astar_stamp;
                    g_score[nnode] = ng;
                    parent[nnode] = node as i32;
                    heap.push(HeapItem {
                        f: ng + h_est(x, y, nl),
                        g: ng,
                        node: nnode,
                    });
                }
            }
        }
    }
    eprintln!("FAIL_EMPTY ei={} {} exp={} x={}..{} y={}..{} lm={:#x} ({},{},L{})->({},{},L{})", edge_idx, net.name, expanded, min_x, max_x, min_y, max_y, l_mask_vis, src.gx, src.gy, src.layer, dst.gx, dst.gy, dst.layer);
    if edge_idx == 22 && max_expanded == 240_000 { eprintln!("  E22_P0 y={}..{} h_src={} h_br={} h_no={}", min_y, max_y, h_est(src.gx,src.gy,src.layer), h_est(390,425,1), h_est(390,250,1)); }
    if max_expanded == 240_000 { eprintln!("P0_FAIL_EMPTY ei={} {} exp={} ({},{},L{})->({},{},L{})", edge_idx, net.name, expanded, src.gx, src.gy, src.layer, dst.gx, dst.gy, dst.layer); }
    None
}

fn main() {
    let args: Vec<String> = env::args().collect();
    if args.len() != 3 {
        eprintln!("Usage: charm_router <in.txt> <out.txt>");
        std::process::exit(1);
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
                let fpk: u8 = if t.len() > 5 { t[5].parse().unwrap() } else { 0 };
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
                let width = if !is_rf && !is_power && !is_diff { 0.092 } else { w0 };
                let clearance = if is_rf { c0.max(0.175) } else if is_power { c0.max(0.115) } else if is_diff { c0.max(0.105) } else { 0.092 };
                nets.insert(id, NetInfo { id, name, width, clearance, is_rf, is_power, is_diff });
            }
            "PAD" => {
                pads.push(Pad {
                    net_id: t[1].parse().unwrap(),
                    x1: t[2].parse().unwrap(),
                    y1: t[3].parse().unwrap(),
                    x2: t[4].parse().unwrap(),
                    y2: t[5].parse().unwrap(),
                    layer_mask: t[6].parse().unwrap(),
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
        let _ = nid;
        for p in plist {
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
    for s in pre_segs { grid.add_seg(s); }
    for v in pre_vias { grid.add_via(v); }

    let mut all_edges: Vec<(u32, usize, usize, f64)> = Vec::new();
    for (&nid, plist) in &ports_by_net {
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
        let pa = if na.is_rf || na.name == "U13_CT" { 0 }
            else if (na.is_power && na.width >= 0.15) || na.name == "BOOT_PAD" || na.name == "GNSS_MCU_RXD" { 1 }
            else if na.name.starts_with("MIPI_") || na.name.starts_with("HX_QSPI_") || na.name.starts_with("SPI_") || na.name.starts_with("SPI3_") || na.name.starts_with("OLED_") || na.name.starts_with("EMMC_") || na.name == "LCD_TE" { 2 }
            else if na.name.starts_with("CAM_") || na.name.starts_with("USB_") || na.name.starts_with("EG_") || na.name.starts_with("SIM_") || na.name.starts_with("USIM_") || na.name.starts_with("XTAL_") || na.name.starts_with("FB_3V") || na.name.starts_with("MODEM_") || na.name.starts_with("I2S_") || na.name.starts_with("SPK_") || na.name.starts_with("IMU_") || na.name.starts_with("GNSS_") || na.name.starts_with("RF_SW_") || na.name.starts_with("SW") || na.name.starts_with("DSI_") || na.name.starts_with("CHG_") || na.name.starts_with("BQ_") || na.name == "BOOT_PAD" || na.name == "CHIP_PU" || na.name == "DISP_PWR_EN" || na.name == "EXP_INT_N" { 3 }
            else if na.is_power { 4 }
            else { 5 };
        let pb = if nb.is_rf || nb.name == "U13_CT" { 0 }
            else if (nb.is_power && nb.width >= 0.15) || nb.name == "BOOT_PAD" || nb.name == "GNSS_MCU_RXD" { 1 }
            else if nb.name.starts_with("MIPI_") || nb.name.starts_with("HX_QSPI_") || nb.name.starts_with("SPI_") || nb.name.starts_with("SPI3_") || nb.name.starts_with("OLED_") || nb.name.starts_with("EMMC_") || nb.name == "LCD_TE" { 2 }
            else if nb.name.starts_with("CAM_") || nb.name.starts_with("USB_") || nb.name.starts_with("EG_") || nb.name.starts_with("SIM_") || nb.name.starts_with("USIM_") || nb.name.starts_with("XTAL_") || nb.name.starts_with("FB_3V") || nb.name.starts_with("MODEM_") || nb.name.starts_with("I2S_") || nb.name.starts_with("SPK_") || nb.name.starts_with("IMU_") || nb.name.starts_with("GNSS_") || nb.name.starts_with("RF_SW_") || nb.name.starts_with("SW") || nb.name.starts_with("DSI_") || nb.name.starts_with("CHG_") || nb.name.starts_with("BQ_") || nb.name == "BOOT_PAD" || nb.name == "CHIP_PU" || nb.name == "DISP_PWR_EN" || nb.name == "EXP_INT_N" { 3 }
            else if nb.is_power { 4 }
            else { 5 };
        pa.cmp(&pb).then_with(|| a.3.partial_cmp(&b.3).unwrap_or(Ordering::Equal))
    });

    let mut g_score = vec![0i32; NL * NXY];
    let mut parent = vec![-1i32; NL * NXY];
    let mut seen = vec![0u32; NL * NXY];
    let mut stamp_id = 4u32;
    let mut h2d_cache: HashMap<(u16, usize), Vec<i32>> = HashMap::new();

        let update_halo = |g: &mut Grid, p: &Port, delta: i16| {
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
                if d2 > 0 && d2 < 41 { return true; }
            }
        }
        false
    };
    // ── Phase 1: Pass 0 (clean, 0-congestion routing) ──
    let t_pf = std::time::Instant::now();
    let n_edges = all_edges.len();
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
        // Seed remaining non-RF edges onto the grid one-by-one with allow_congestion=true
        let seed_list: Vec<usize> = (0..n_edges).filter(|&ei| edge_routes[ei].is_none() && !nets[&all_edges[ei].0].is_rf).collect();
        for &ei in &seed_list {
            let (nid, ia, ib, _) = all_edges[ei];
            let net = &nets[&nid];
            let plist = &ports_by_net[&nid];
            stamp_id += 8;
            if let Some((segs, vias)) = route_edge(&grid, net, &plist[ia], &plist[ib], true, 220, 90_000, ei, &mut g_score, &mut parent, &mut seen, stamp_id, &mut h2d_cache, false)
                .or_else(|| { stamp_id += 8; route_edge(&grid, net, &plist[ib], &plist[ia], true, 220, 90_000, ei, &mut g_score, &mut parent, &mut seen, stamp_id, &mut h2d_cache, false) }) {
                let sids: Vec<usize> = segs.iter().map(|&s| grid.add_seg(s)).collect();
                let vids: Vec<usize> = vias.iter().map(|&v| grid.add_via(v)).collect();
                edge_routes[ei] = Some((segs, vias, sids, vids));
                update_halo(&mut grid, &plist[ia], -1);
                update_halo(&mut grid, &plist[ib], -1);
            }
        }
        let mut best_confl = usize::MAX;
        let mut best_snap: Option<Vec<Option<(Vec<Seg>, Vec<Via>)>>> = None;
        for pf_it in 1..=14usize {
            if t_gpf.elapsed().as_secs_f64() > 135.0 { break; }
            let mut confl: Vec<usize> = (0..n_edges).filter(|&ei| !nets[&all_edges[ei].0].is_rf && (edge_routes[ei].is_none() || edge_conflicts(&grid, &edge_routes[ei], all_edges[ei].0))).collect();
            if confl.is_empty() {
                eprintln!("Asynch PF converged in {} iters ({:.1}s): 0 conflicts!", pf_it - 1, t_gpf.elapsed().as_secs_f64());
                best_snap = None;
                break;
            }
            if confl.len() > 1 {
                let rot = (pf_it * 5) % confl.len();
                confl.rotate_left(rot);
            }
            let pres_pf = (160i32 + (pf_it as i32) * 85).min(980);
            let pf_exp = if pf_it <= 4 { 75_000 } else if confl.len() <= 25 { 240_000 } else { 110_000 };
            for &ei in &confl {
                if t_gpf.elapsed().as_secs_f64() > 135.0 { break; }
                // Skip if an earlier re-route in this round already resolved ei's conflicts!
                if edge_routes[ei].is_some() && !edge_conflicts(&grid, &edge_routes[ei], all_edges[ei].0) {
                    continue;
                }
                if let Some((ref segs, ref vias, _, _)) = edge_routes[ei] {
                    for sg in segs {
                        if !grid.seg_all_conflicts(sg).is_empty() {
                            let steps = (sg.x2 - sg.x1).abs().max((sg.y2 - sg.y1).abs()).max(1);
                            for k in 0..=steps {
                                let gx = sg.x1 + (sg.x2 - sg.x1) * k / steps;
                                let gy = sg.y1 + (sg.y2 - sg.y1) * k / steps;
                                let nn = idx(sg.layer, gx, gy);
                                grid.hist[nn] = grid.hist[nn].saturating_add(45);
                            }
                        }
                    }
                    let nid = all_edges[ei].0;
                    for v in vias {
                        if !grid.via_step_clear(v.x, v.y, nid, v.dia, v.drill, v.clr).is_empty() {
                            for l in 0..NL {
                                let nn = idx(l, v.x, v.y);
                                grid.hist[nn] = grid.hist[nn].saturating_add(45);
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
                if let Some((segs, vias)) = route_edge(&grid, net, pa, pb, true, pres_pf, pf_exp, ei, &mut g_score, &mut parent, &mut seen, stamp_id, &mut h2d_cache, false)
                    .or_else(|| { stamp_id += 8; route_edge(&grid, net, pb, pa, true, pres_pf, pf_exp, ei, &mut g_score, &mut parent, &mut seen, stamp_id, &mut h2d_cache, false) }) {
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
            let Some((t_segs, t_vias)) = route_edge(&grid, net, &plist[ia], &plist[ib], true, 160, 160_000, ei, &mut g_score, &mut parent, &mut seen, stamp_id, &mut h2d_cache, false)
                .or_else(|| { stamp_id += 8; route_edge(&grid, net, &plist[ib], &plist[ia], true, 160, 160_000, ei, &mut g_score, &mut parent, &mut seen, stamp_id, &mut h2d_cache, false) }) else { continue; };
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
            if t_pol.elapsed().as_secs_f64() > 20.0 { break; }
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

            // 2) Trial route with congestion to seed local cluster
            let pres0 = if pol_fc[ei] == 0 { 160 } else { 240 };
            stamp_id += 8;
            let c_res = route_edge(&grid, net, pa, pb, true, pres0, 600_000, ei, &mut g_score, &mut parent, &mut seen, stamp_id, &mut h2d_cache, false)
                .or_else(|| { stamp_id += 8; route_edge(&grid, net, pb, pa, true, pres0, 600_000, ei, &mut g_score, &mut parent, &mut seen, stamp_id, &mut h2d_cache, true) });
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
            if bset.len() > 20 || bset.iter().any(|&bi| nets[&all_edges[bi].0].is_rf || edge_routes[bi].is_none()) {
                eprintln!("  LMPF_REJ ei={} {} reason=bset_cap({})", ei, net.name, bset.len());
                pol_fc[ei] += 1;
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
            for lpf_it in 1..=4usize {
                if t_pol.elapsed().as_secs_f64() > 20.0 { break; }
                let pres_l = 180i32 + (lpf_it as i32) * 140;
                // On it 1, route bset (skipping ei which is placed); on it >= 2, re-route conflicting cluster edges!
                let mut to_route: Vec<usize> = Vec::new();
                if lpf_it == 1 {
                    for &ci in &cluster[1..] { to_route.push(ci); }
                } else {
                    let any_none = cluster.iter().any(|&ci| edge_routes[ci].is_none());
                    for (idx_c, &ci) in cluster.iter().enumerate() {
                        if any_none || idx_c == 0 || edge_conflicts(&grid, &edge_routes[ci], all_edges[ci].0) {
                            to_route.push(ci);
                        }
                    }
                    // Rotate order by lpf_it so ei & blockers take turns going first!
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
                                grid.hist[nn] = grid.hist[nn].saturating_add(110);
                                local_hist.push((nn, 110));
                            }
                        }
                        for v in vias {
                            for l in 0..NL {
                                let nn = idx(l, v.x, v.y);
                                grid.hist[nn] = grid.hist[nn].saturating_add(110);
                                local_hist.push((nn, 110));
                            }
                        }
                    }
                    if let Some((_, _, sids, vids)) = edge_routes[ci].take() {
                        for si in sids { grid.remove_seg(si); }
                        for vi in vids { grid.remove_via(vi); }
                    }
                }

                // Route each edge in to_route: try clean first, else allow_cong ONLY against OTHER cluster edges (or absorb 1-2 new non-RF neighbors up to cluster cap 14)!
                for &ci in &to_route {
                    let (cnid, cia, cib, _) = all_edges[ci];
                    let cnet = &nets[&cnid];
                    let cpl = &ports_by_net[&cnid];
                    let (cp0, cp1) = if (lpf_it & 1) == 0 { (&cpl[cia], &cpl[cib]) } else { (&cpl[cib], &cpl[cia]) };
                    stamp_id += 8;
                    if let Some((rs, rv)) = route_edge(&grid, cnet, cp0, cp1, false, 0, 90_000, ci, &mut g_score, &mut parent, &mut seen, stamp_id, &mut h2d_cache, lpf_it >= 4).or_else(|| { if lpf_it >= 3 { stamp_id += 8; route_edge(&grid, cnet, cp1, cp0, false, 0, 90_000, ci, &mut g_score, &mut parent, &mut seen, stamp_id, &mut h2d_cache, lpf_it >= 4) } else { None } }) {
                        let sids: Vec<usize> = rs.iter().map(|&s| grid.add_seg(s)).collect();
                        let vids: Vec<usize> = rv.iter().map(|&v| grid.add_via(v)).collect();
                        edge_routes[ci] = Some((rs, rv, sids, vids));
                        continue;
                    }
                    if lpf_it < 4 {
                        stamp_id += 8;
                        if let Some((rs, rv)) = route_edge(&grid, cnet, cp0, cp1, true, pres_l, 90_000, ci, &mut g_score, &mut parent, &mut seen, stamp_id, &mut h2d_cache, lpf_it >= 3) {
                            // Check any outside-cluster conflicts; absorb up to cluster len 22 if non-RF
                            let mut extra = Vec::new();
                            let mut bad_out = false;
                            for sg in &rs {
                                for cid in grid.seg_all_conflicts(sg) {
                                    if cid == usize::MAX { bad_out = true; break; }
                                    if !cluster.contains(&cid) {
                                        if nets[&all_edges[cid].0].is_rf || edge_routes[cid].is_none() || cluster.len() + extra.len() >= 22 {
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
                                            if nets[&all_edges[cid].0].is_rf || edge_routes[cid].is_none() || cluster.len() + extra.len() >= 22 {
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
                let Some((t_segs, t_vias)) = route_edge(&grid, net, &plist[ia], &plist[ib], true, 180, 500_000, ei, &mut g_score, &mut parent, &mut seen, stamp_id, &mut h2d_cache, false)
                    .or_else(|| { stamp_id += 8; route_edge(&grid, net, &plist[ib], &plist[ia], true, 180, 500_000, ei, &mut g_score, &mut parent, &mut seen, stamp_id, &mut h2d_cache, false) }) else { continue; };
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
            conflict_cnt = n_edges - cur_ok;
            if gained == 0 { break; }
        }
    }

    // ── Phase 2.5: Single-Edge Focused PF (SEF-PF) — solves one residual edge at a time, 100% monotone! ──
    for sef_pass in 0..2usize {
        if conflict_cnt == 0 || (sef_pass == 0 && conflict_cnt > 24) || (sef_pass == 1 && conflict_cnt > 8) {
            continue;
        }
        let t_pf2 = std::time::Instant::now();
        h2d_cache.clear();
        for h in grid.hist.iter_mut() { *h /= 3; }
        let rem2: Vec<usize> = (0..n_edges).filter(|&ei| edge_routes[ei].is_none() && !nets[&all_edges[ei].0].is_rf).collect();
        let mut sef_gained = 0usize;
        let pres_seed = if sef_pass == 0 { 320 } else { 150 };
        let cl_seed_cap = if sef_pass == 0 { 40 } else { 64 };
        let cl_grow_cap = if sef_pass == 0 { 52 } else { 76 };
        let max_it_s = if sef_pass == 0 { 10usize } else { 12usize };
        let exp_s = if sef_pass == 0 { 360_000 } else { 520_000 };
        let te_cap = if sef_pass == 0 { 18.0 } else { 26.0 };
        let tot_cap = if sef_pass == 0 { 65.0 } else { 75.0 };
        for &ei in &rem2 {
            if t_pf2.elapsed().as_secs_f64() > tot_cap { break; }
            let t_e = std::time::Instant::now();
            let (nid, ia, ib, _) = all_edges[ei];
            let net = &nets[&nid];
            let plist = &ports_by_net[&nid];
            stamp_id += 8;
            let Some((seed_s, seed_v)) = route_edge(&grid, net, &plist[ia], &plist[ib], true, pres_seed, 800_000, ei, &mut g_score, &mut parent, &mut seen, stamp_id, &mut h2d_cache, false)
                .or_else(|| { stamp_id += 8; route_edge(&grid, net, &plist[ib], &plist[ia], true, pres_seed, 800_000, ei, &mut g_score, &mut parent, &mut seen, stamp_id, &mut h2d_cache, false) }) else {
                    continue;
                };
            let mut active: Vec<usize> = vec![ei];
            let mut saved_map: Vec<(usize, Option<(Vec<Seg>, Vec<Via>)>)> = vec![(ei, None)];
            for sg in &seed_s {
                for c in grid.seg_all_conflicts(sg) {
                    if c != usize::MAX && !nets[&all_edges[c].0].is_rf && !active.contains(&c) { active.push(c); }
                }
            }
            for v in &seed_v {
                for c in grid.via_step_clear(v.x, v.y, nid, v.dia, v.drill, v.clr) {
                    if c != usize::MAX && !nets[&all_edges[c].0].is_rf && !active.contains(&c) { active.push(c); }
                }
            }
            if active.len() > cl_seed_cap { continue; }
            {
                let sids: Vec<usize> = seed_s.iter().map(|&s| grid.add_seg(s)).collect();
                let vids: Vec<usize> = seed_v.iter().map(|&v| grid.add_via(v)).collect();
                edge_routes[ei] = Some((seed_s, seed_v, sids, vids));
            }
            let mut local_h: Vec<(usize, u16)> = Vec::new();
            let mut ok_e = false;
            for it2 in 1..=max_it_s {
                if t_e.elapsed().as_secs_f64() > te_cap || t_pf2.elapsed().as_secs_f64() > tot_cap { break; }
                let mut confl2: Vec<usize> = active.iter().copied()
                    .filter(|&ci| edge_routes[ci].is_none() || edge_conflicts(&grid, &edge_routes[ci], all_edges[ci].0))
                    .collect();
                if confl2.is_empty() { ok_e = true; break; }
                if confl2.len() > 1 {
                    let rot = it2 % confl2.len();
                    confl2.rotate_left(rot);
                }
                let pres2 = 220i32 + (it2 as i32) * 140;
                for &ci in &confl2 {
                    if t_e.elapsed().as_secs_f64() > te_cap { break; }
                    if edge_routes[ci].is_some() && !edge_conflicts(&grid, &edge_routes[ci], all_edges[ci].0) { continue; }
                    if let Some((ref segs, ref vias, _, _)) = edge_routes[ci] {
                        for sg in segs {
                            if !grid.seg_all_conflicts(sg).is_empty() {
                                let steps = (sg.x2 - sg.x1).abs().max((sg.y2 - sg.y1).abs()).max(1);
                                for k in 0..=steps {
                                    let nn = idx(sg.layer, sg.x1 + (sg.x2 - sg.x1) * k / steps, sg.y1 + (sg.y2 - sg.y1) * k / steps);
                                    grid.hist[nn] = grid.hist[nn].saturating_add(95);
                                    local_h.push((nn, 95));
                                }
                            }
                        }
                        let cnid = all_edges[ci].0;
                        for v in vias {
                            if !grid.via_step_clear(v.x, v.y, cnid, v.dia, v.drill, v.clr).is_empty() {
                                for l in 0..NL {
                                    let nn = idx(l, v.x, v.y);
                                    grid.hist[nn] = grid.hist[nn].saturating_add(95);
                                    local_h.push((nn, 95));
                                }
                            }
                        }
                    }
                    if let Some((os, ov, sids, vids)) = edge_routes[ci].take() {
                        for si in sids { grid.remove_seg(si); }
                        for vi in vids { grid.remove_via(vi); }
                        if !saved_map.iter().any(|&(id, _)| id == ci) { saved_map.push((ci, Some((os, ov)))); }
                    }
                    let (cnid, cia, cib, _) = all_edges[ci];
                    let cnet = &nets[&cnid];
                    let cpl = &ports_by_net[&cnid];
                    let (pa, pb) = if (it2 & 1) == 0 { (&cpl[cia], &cpl[cib]) } else { (&cpl[cib], &cpl[cia]) };
                    stamp_id += 8;
                    let allow_c = it2 < max_it_s;
                    if let Some((segs, vias)) = route_edge(&grid, cnet, pa, pb, allow_c, pres2, exp_s, ci, &mut g_score, &mut parent, &mut seen, stamp_id, &mut h2d_cache, false)
                        .or_else(|| { stamp_id += 8; route_edge(&grid, cnet, pb, pa, allow_c, pres2, exp_s, ci, &mut g_score, &mut parent, &mut seen, stamp_id, &mut h2d_cache, false) }) {
                        let mut bad_ext = false;
                        let mut new_c = Vec::new();
                        for sg in &segs {
                            for c in grid.seg_all_conflicts(sg) {
                                if c == usize::MAX { bad_ext = true; break; }
                                if !active.contains(&c) {
                                    if nets[&all_edges[c].0].is_rf || active.len() + new_c.len() >= cl_grow_cap { bad_ext = true; break; }
                                    if !new_c.contains(&c) { new_c.push(c); }
                                }
                            }
                            if bad_ext { break; }
                        }
                        if !bad_ext {
                            for v in &vias {
                                for c in grid.via_step_clear(v.x, v.y, cnid, v.dia, v.drill, v.clr) {
                                    if c == usize::MAX { bad_ext = true; break; }
                                    if !active.contains(&c) {
                                        if nets[&all_edges[c].0].is_rf || active.len() + new_c.len() >= cl_grow_cap { bad_ext = true; break; }
                                        if !new_c.contains(&c) { new_c.push(c); }
                                    }
                                }
                                if bad_ext { break; }
                            }
                        }
                        if !bad_ext {
                            for c in new_c { active.push(c); }
                            let sids: Vec<usize> = segs.iter().map(|&s| grid.add_seg(s)).collect();
                            let vids: Vec<usize> = vias.iter().map(|&v| grid.add_via(v)).collect();
                            edge_routes[ci] = Some((segs, vias, sids, vids));
                        }
                    }
                }
                if active.iter().all(|&ci| edge_routes[ci].is_some() && !edge_conflicts(&grid, &edge_routes[ci], all_edges[ci].0)) {
                    ok_e = true;
                    break;
                }
            }
            if !ok_e && active.len() <= 8 {
                for &ci in &active {
                    if let Some((os, ov, sids, vids)) = edge_routes[ci].take() {
                        for si in sids { grid.remove_seg(si); }
                        for vi in vids { grid.remove_via(vi); }
                        if !saved_map.iter().any(|&(id, _)| id == ci) { saved_map.push((ci, Some((os, ov)))); }
                    }
                }
                let mut all_det = true;
                for &ci in &active {
                    let (cnid, cia, cib, _) = all_edges[ci];
                    let cnet = &nets[&cnid];
                    let cpl = &ports_by_net[&cnid];
                    stamp_id += 8;
                    if let Some((segs, vias)) = route_edge(&grid, cnet, &cpl[cia], &cpl[cib], false, 0, 320_000, ci, &mut g_score, &mut parent, &mut seen, stamp_id, &mut h2d_cache, false)
                        .or_else(|| { stamp_id += 8; route_edge(&grid, cnet, &cpl[cib], &cpl[cia], false, 0, 320_000, ci, &mut g_score, &mut parent, &mut seen, stamp_id, &mut h2d_cache, false) }) {
                        let sids: Vec<usize> = segs.iter().map(|&s| grid.add_seg(s)).collect();
                        let vids: Vec<usize> = vias.iter().map(|&v| grid.add_via(v)).collect();
                        edge_routes[ci] = Some((segs, vias, sids, vids));
                    } else {
                        all_det = false;
                        break;
                    }
                }
                if all_det { ok_e = true; }
            }
            if ok_e {
                sef_gained += 1;
                update_halo(&mut grid, &plist[ia], -1);
                update_halo(&mut grid, &plist[ib], -1);
                eprintln!("  SEF-PF[p{}] WIN {} (cluster={}, {:.1}s)", sef_pass, net.name, active.len(), t_e.elapsed().as_secs_f64());
            } else {
                for &(ci, _) in &saved_map {
                    if let Some((_, _, sids, vids)) = edge_routes[ci].take() {
                        for si in sids { grid.remove_seg(si); }
                        for vi in vids { grid.remove_via(vi); }
                    }
                }
                for (ci, opt) in saved_map {
                    if let Some((os, ov)) = opt {
                        let sids: Vec<usize> = os.iter().map(|&s| grid.add_seg(s)).collect();
                        let vids: Vec<usize> = ov.iter().map(|&v| grid.add_via(v)).collect();
                        edge_routes[ci] = Some((os, ov, sids, vids));
                    }
                }
                for (nn, d) in local_h { grid.hist[nn] = grid.hist[nn].saturating_sub(d); }
                eprintln!("  SEF-PF[p{}] REJ {} (cluster={}, {:.1}s)", sef_pass, net.name, active.len(), t_e.elapsed().as_secs_f64());
            }
        }
        let after_p25 = (0..n_edges).filter(|&ei| edge_routes[ei].is_some()).count();
        eprintln!("After Phase 2.5 SEF-PF[p{}] ({:.1}s): +{} -> routed={}/{}", sef_pass, t_pf2.elapsed().as_secs_f64(), sef_gained, after_p25, n_edges);
        conflict_cnt = n_edges - after_p25;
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
                let Some((t_segs, t_vias)) = route_edge(&grid, net, &plist[ia], &plist[ib], true, 180, 500_000, ei, &mut g_score, &mut parent, &mut seen, stamp_id, &mut h2d_cache, false)
                    .or_else(|| { stamp_id += 8; route_edge(&grid, net, &plist[ib], &plist[ia], true, 180, 500_000, ei, &mut g_score, &mut parent, &mut seen, stamp_id, &mut h2d_cache, false) }) else { continue; };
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

    // Final cleanup: drop any remaining overlapping edges and re-route cleanly (shortest first) with congestion disabled.
    let mut failed = 0usize;
    if conflict_cnt > 0 {
        h2d_cache.clear();
        for ei in 0..all_edges.len() {
    
            if edge_conflicts(&grid, &edge_routes[ei], all_edges[ei].0) {
                if let Some((_os, _ov, osids, ovids)) = edge_routes[ei].take() {
                    for si in osids { grid.remove_seg(si); }
                    for vi in ovids { grid.remove_via(vi); }
                }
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

    let out = File::create(&args[2]).expect("create output");
    let mut w = BufWriter::new(out);
    for (ei, route) in edge_routes.iter().enumerate() {
        let (nid, _, _, _) = all_edges[ei];
        let net = &nets[&nid];
        if let Some((segs, vias, _, _)) = route {
            for s in segs {
                writeln!(w, "SEG\t{}\t{}\t{:.3}\t{:.3}\t{:.3}\t{:.3}\t{:.3}",
                    net.name, s.layer,
                    s.x1 as f64 / SCALE, s.y1 as f64 / SCALE,
                    s.x2 as f64 / SCALE, s.y2 as f64 / SCALE, s.width).unwrap();
            }
            for v in vias {
                writeln!(w, "VIA\t{}\t{:.3}\t{:.3}\t{:.3}\t{:.3}",
                    net.name, v.x as f64 / SCALE, v.y as f64 / SCALE, v.dia, v.drill).unwrap();
            }
        }
    }
    w.flush().unwrap();
    eprintln!("Wrote {} ({} failed)", args[2], failed);
}
