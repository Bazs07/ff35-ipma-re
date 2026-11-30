//! Big-endian memory bus for Renesas M32192 (Focus Mk3.5 IPMA).
//!
//! Address map:
//! - Flash / EXE:  0x0001_0000 .. 0x0010_0000 (960 KiB, RO by default)
//! - Main RAM:     0x0080_0000 .. 0x0084_0000 (256 KiB, RW)
//! - Calibration:  0x0090_0000 .. 0x0091_0000 (64 KiB, loaded at 0x0090_2000)
//! - Sparse pages: any other 4 KiB page touched (optional auto-alloc + tracking)

use std::collections::BTreeMap;

pub const FLASH_BASE: u32 = 0x0001_0000;
pub const FLASH_SIZE: usize = 0x0010_0000; // 1 MiB (covers up to 0x0011_0000)

pub const RAM_BASE: u32 = 0x0080_0000;
pub const RAM_SIZE: usize = 0x0008_0000; // 512 KiB (0x800000..0x880000, covers RAM + vision ring/scratch buffers)

pub const CAL_BASE: u32 = 0x0090_0000;
pub const CAL_LOAD_ADDR: u32 = 0x0090_2000;
pub const CAL_SIZE: usize = 0x0001_0000; // 64 KiB

/// TI DM6437 Host Port Interface (HPI) window on M32192 external bus.
pub const HPI_BASE: u32 = 0x0010_0000;
pub const HPI_SIZE: u32 = 0x0000_0020;

/// TI DM6437 DSP address windows reachable over HPI.
pub const DSP_DDR2_BASE: u32 = 0x8000_0000;
pub const DSP_DDR2_SIZE: u32 = 0x0200_0000; // 32 MiB (0x80000000..0x82000000)
pub const DSP_L2_BASE: u32 = 0x1080_0000;
pub const DSP_L2_SIZE: u32 = 0x0002_0000; // 128 KiB (0x10800000..0x10820000)

/// Emulated TI DM6437 HPI peripheral (`0x0010_0000..0x0010_0020`).
///
/// Register map (32-bit word accesses):
/// - `+0x00`: HPIC write
/// - `+0x04`: HPID auto-increment write (writes LE32 to DSP `[HPIA]`, `HPIA += 4`)
/// - `+0x08`: HPIA write (sets 32-bit DSP address)
/// - `+0x0C`: HPID fixed write (writes LE32 to DSP `[HPIA]`, no increment)
/// - `+0x10`: HPIC read
/// - `+0x14`: HPID auto-increment read (reads LE32 from DSP `[HPIA]`, `HPIA += 4`)
/// - `+0x1C`: HPID fixed read (reads LE32 from DSP `[HPIA]`, no increment; `HPIA == 0` counts as OEM flush)
#[derive(Debug, Clone)]
pub struct HpiDevice {
    pub hpic: u32,
    pub hpia: u32,
    pub ddr2_base: u32,
    /// Sparse 4 KiB pages backing DSP DDR2 (`0x8000_0000..0x8200_0000`) and L2 (`0x1080_0000..0x1082_0000`).
    pages: BTreeMap<u32, Box<[u8; 4096]>>,
    /// Number of 32-bit HPID data words read (excluding `HPIA == 0` flushes).
    pub read_words: u64,
    /// Number of 32-bit HPID data words written.
    pub write_words: u64,
    /// Number of OEM HPI flushes (`HPIA = 0` followed by fixed HPID read `+0x1C`).
    pub flush_count: u64,
}

impl HpiDevice {
    pub fn new() -> Self {
        Self {
            hpic: 0,
            hpia: 0,
            ddr2_base: DSP_DDR2_BASE,
            pages: BTreeMap::new(),
            read_words: 0,
            write_words: 0,
            flush_count: 0,
        }
    }

    pub fn is_valid_dsp_range(addr: u32, len: usize) -> bool {
        if len == 0 {
            return true;
        }
        let Some(end) = (addr as u64).checked_add(len as u64) else {
            return false;
        };
        let in_ddr2 = (addr as u64) >= (DSP_DDR2_BASE as u64)
            && end <= (DSP_DDR2_BASE as u64 + DSP_DDR2_SIZE as u64);
        let in_l2 = (addr as u64) >= (DSP_L2_BASE as u64)
            && end <= (DSP_L2_BASE as u64 + DSP_L2_SIZE as u64);
        in_ddr2 || in_l2
    }

    /// Populate raw little-endian bytes into DSP DDR2 (`0x8000_0000..0x8200_0000`) or L2 (`0x1080_0000..0x1082_0000`).
    pub fn write_dsp_bytes(&mut self, dsp_addr: u32, data: &[u8]) -> Result<(), String> {
        if !Self::is_valid_dsp_range(dsp_addr, data.len()) {
            return Err(format!(
                "DSP write out of DDR2/L2 range: addr=0x{dsp_addr:08X} len=0x{:X}",
                data.len()
            ));
        }
        let mut cur = dsp_addr;
        let mut off = 0usize;
        while off < data.len() {
            let page_addr = cur & !0xFFF;
            let page_off = (cur & 0xFFF) as usize;
            let chunk = (4096 - page_off).min(data.len() - off);
            let page = self
                .pages
                .entry(page_addr)
                .or_insert_with(|| Box::new([0u8; 4096]));
            page[page_off..page_off + chunk].copy_from_slice(&data[off..off + chunk]);
            cur = cur.wrapping_add(chunk as u32);
            off += chunk;
        }
        Ok(())
    }

    /// Read raw little-endian bytes from DSP DDR2 or L2.
    pub fn read_dsp_bytes(&self, dsp_addr: u32, len: usize) -> Result<Vec<u8>, String> {
        if !Self::is_valid_dsp_range(dsp_addr, len) {
            return Err(format!(
                "DSP read out of DDR2/L2 range: addr=0x{dsp_addr:08X} len=0x{len:X}"
            ));
        }
        let mut out = vec![0u8; len];
        let mut cur = dsp_addr;
        let mut off = 0usize;
        while off < len {
            let page_addr = cur & !0xFFF;
            let page_off = (cur & 0xFFF) as usize;
            let chunk = (4096 - page_off).min(len - off);
            if let Some(page) = self.pages.get(&page_addr) {
                out[off..off + chunk].copy_from_slice(&page[page_off..page_off + chunk]);
            }
            cur = cur.wrapping_add(chunk as u32);
            off += chunk;
        }
        Ok(out)
    }

    #[inline]
    fn read_dsp_u8(&self, addr: u32) -> u8 {
        if let Some(page) = self.pages.get(&(addr & !0xFFF)) {
            page[(addr & 0xFFF) as usize]
        } else {
            0
        }
    }

    #[inline]
    fn write_dsp_u8(&mut self, addr: u32, val: u8) {
        let page = self
            .pages
            .entry(addr & !0xFFF)
            .or_insert_with(|| Box::new([0u8; 4096]));
        page[(addr & 0xFFF) as usize] = val;
    }

    /// Read a 32-bit little-endian integer from DSP memory at `addr` (returned as native `u32` value).
    #[inline]
    pub fn read_dsp_u32_le(&self, addr: u32) -> u32 {
        let b0 = self.read_dsp_u8(addr);
        let b1 = self.read_dsp_u8(addr.wrapping_add(1));
        let b2 = self.read_dsp_u8(addr.wrapping_add(2));
        let b3 = self.read_dsp_u8(addr.wrapping_add(3));
        u32::from_le_bytes([b0, b1, b2, b3])
    }

    /// Write a 32-bit native integer value as little-endian bytes to DSP memory at `addr`.
    #[inline]
    pub fn write_dsp_u32_le(&mut self, addr: u32, val: u32) {
        let bytes = val.to_le_bytes();
        for (i, &b) in bytes.iter().enumerate() {
            self.write_dsp_u8(addr.wrapping_add(i as u32), b);
        }
    }

    pub fn mmio_read_u32(&mut self, off: u32) -> Result<u32, MemError> {
        match off {
            0x08 => Ok(self.hpia),
            0x10 => Ok(self.hpic),
            0x14 => {
                // HPID auto-increment read
                let val = self.read_dsp_u32_le(self.hpia);
                self.hpia = self.hpia.wrapping_add(4);
                self.read_words += 1;
                Ok(val)
            }
            0x1C => {
                // HPID fixed read (no HPIA increment; HPIA == 0 is OEM flush)
                if self.hpia == 0 {
                    self.flush_count += 1;
                    Ok(0)
                } else {
                    let val = self.read_dsp_u32_le(self.hpia);
                    self.read_words += 1;
                    Ok(val)
                }
            }
            _ => Err(MemError::UnmappedRead {
                addr: HPI_BASE + off,
                size: 4,
            }),
        }
    }

    pub fn mmio_write_u32(&mut self, off: u32, val: u32) -> Result<(), MemError> {
        match off {
            0x00 => {
                self.hpic = val;
                Ok(())
            }
            0x04 => {
                // HPID auto-increment write
                let a = self.hpia;
                self.write_dsp_u32_le(a, val);
                self.hpia = a.wrapping_add(4);
                self.write_words += 1;
                Ok(())
            }
            0x08 => {
                self.hpia = val;
                Ok(())
            }
            0x0C => {
                // HPID fixed write (no increment)
                let a = self.hpia;
                self.write_dsp_u32_le(a, val);
                self.write_words += 1;
                Ok(())
            }
            _ => Err(MemError::UnmappedWrite {
                addr: HPI_BASE + off,
                size: 4,
                value: val,
            }),
        }
    }
}

impl Default for HpiDevice {
    fn default() -> Self {
        Self::new()
    }
}

#[derive(Debug, Clone)]
pub enum MemError {
    UnmappedRead { addr: u32, size: u8 },
    UnmappedWrite { addr: u32, size: u8, value: u32 },
    ReadOnlyWrite { addr: u32, size: u8, value: u32 },
    UnalignedAccess { addr: u32, size: u8 },
}

impl std::fmt::Display for MemError {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        match self {
            MemError::UnmappedRead { addr, size } => {
                write!(f, "unmapped {size}-byte read at 0x{addr:08X}")
            }
            MemError::UnmappedWrite { addr, size, value } => {
                write!(f, "unmapped {size}-byte write 0x{value:X} at 0x{addr:08X}")
            }
            MemError::ReadOnlyWrite { addr, size, value } => {
                write!(f, "read-only {size}-byte write 0x{value:X} at 0x{addr:08X}")
            }
            MemError::UnalignedAccess { addr, size } => {
                write!(f, "unaligned {size}-byte access at 0x{addr:08X}")
            }
        }
    }
}

impl std::error::Error for MemError {}

pub struct MemoryBus {
    pub flash: Vec<u8>,
    pub ram: Vec<u8>,
    pub cal: Vec<u8>,
    /// Optional sparse 4 KiB pages for MMIO/scratch regions outside Flash/RAM/Cal.
    pub sparse: BTreeMap<u32, Box<[u8; 4096]>>,
    /// If true, accesses outside Flash/RAM/Cal allocate zeroed sparse pages and log the page.
    pub allow_sparse: bool,
    /// If true, reject writes to Flash/Cal.
    pub protect_rom: bool,
    /// Log of unique sparse pages accessed (for auditing unexpected MMIO/RAM touches).
    pub sparse_log: Vec<(u32, bool)>,
    /// Optional emulated TI DM6437 HPI peripheral at `0x0010_0000..0x0010_0020`.
    /// Intercepted before Flash (which nominally spans `0x0001_0000..0x0011_0000`).
    pub hpi: Option<HpiDevice>,
}

impl MemoryBus {
    pub fn new() -> Self {
        Self {
            flash: vec![0xFF; FLASH_SIZE],
            ram: vec![0x00; RAM_SIZE],
            cal: vec![0xFF; CAL_SIZE],
            sparse: BTreeMap::new(),
            allow_sparse: false,
            protect_rom: true,
            sparse_log: Vec::new(),
            hpi: None,
        }
    }

    pub fn attach_hpi(&mut self, hpi: HpiDevice) {
        self.hpi = Some(hpi);
    }

    pub fn clear_ram(&mut self) {
        self.ram.fill(0);
        self.sparse.clear();
        self.sparse_log.clear();
    }

    pub fn load_flash(&mut self, addr: u32, data: &[u8]) -> Result<(), String> {
        if addr < FLASH_BASE {
            return Err(format!("flash load addr 0x{addr:08X} < 0x{FLASH_BASE:08X}"));
        }
        let off = (addr - FLASH_BASE) as usize;
        if off + data.len() > self.flash.len() {
            return Err(format!(
                "flash load overflow: 0x{addr:08X} + 0x{:X} > 0x{:X}",
                data.len(),
                FLASH_BASE as usize + self.flash.len()
            ));
        }
        self.flash[off..off + data.len()].copy_from_slice(data);
        Ok(())
    }

    pub fn load_cal(&mut self, addr: u32, data: &[u8]) -> Result<(), String> {
        if addr < CAL_BASE {
            return Err(format!("cal load addr 0x{addr:08X} < 0x{CAL_BASE:08X}"));
        }
        let off = (addr - CAL_BASE) as usize;
        if off + data.len() > self.cal.len() {
            return Err(format!(
                "cal load overflow: 0x{addr:08X} + 0x{:X} > 0x{:X}",
                data.len(),
                CAL_BASE as usize + self.cal.len()
            ));
        }
        self.cal[off..off + data.len()].copy_from_slice(data);
        Ok(())
    }

    #[inline]
    pub fn read_u8(&mut self, addr: u32) -> Result<u8, MemError> {
        if addr >= RAM_BASE && ((addr - RAM_BASE) as usize) < self.ram.len() {
            return Ok(self.ram[(addr - RAM_BASE) as usize]);
        }
        if addr >= FLASH_BASE && ((addr - FLASH_BASE) as usize) < self.flash.len() {
            return Ok(self.flash[(addr - FLASH_BASE) as usize]);
        }
        if addr >= CAL_BASE && ((addr - CAL_BASE) as usize) < self.cal.len() {
            return Ok(self.cal[(addr - CAL_BASE) as usize]);
        }
        if let Some(page) = self.sparse.get(&(addr & !0xFFF)) {
            return Ok(page[(addr & 0xFFF) as usize]);
        }
        if self.allow_sparse {
            let page_addr = addr & !0xFFF;
            self.sparse_log.push((addr, false));
            self.sparse.insert(page_addr, Box::new([0u8; 4096]));
            return Ok(0);
        }
        Err(MemError::UnmappedRead { addr, size: 1 })
    }

    #[inline]
    pub fn write_u8(&mut self, addr: u32, val: u8) -> Result<(), MemError> {
        if addr >= RAM_BASE && ((addr - RAM_BASE) as usize) < self.ram.len() {
            self.ram[(addr - RAM_BASE) as usize] = val;
            return Ok(());
        }
        if addr >= FLASH_BASE && ((addr - FLASH_BASE) as usize) < self.flash.len() {
            if self.protect_rom {
                return Err(MemError::ReadOnlyWrite {
                    addr,
                    size: 1,
                    value: val as u32,
                });
            }
            self.flash[(addr - FLASH_BASE) as usize] = val;
            return Ok(());
        }
        if addr >= CAL_BASE && ((addr - CAL_BASE) as usize) < self.cal.len() {
            if self.protect_rom {
                return Err(MemError::ReadOnlyWrite {
                    addr,
                    size: 1,
                    value: val as u32,
                });
            }
            self.cal[(addr - CAL_BASE) as usize] = val;
            return Ok(());
        }
        if self.allow_sparse {
            let page_addr = addr & !0xFFF;
            let page = self.sparse.entry(page_addr).or_insert_with(|| {
                self.sparse_log.push((addr, true));
                Box::new([0u8; 4096])
            });
            page[(addr & 0xFFF) as usize] = val;
            return Ok(());
        }
        Err(MemError::UnmappedWrite {
            addr,
            size: 1,
            value: val as u32,
        })
    }

    #[inline]
    pub fn read_u16(&mut self, addr: u32) -> Result<u16, MemError> {
        if addr >= RAM_BASE && ((addr - RAM_BASE) as usize) + 2 <= self.ram.len() {
            let o = (addr - RAM_BASE) as usize;
            return Ok(u16::from_be_bytes([self.ram[o], self.ram[o + 1]]));
        }
        if addr >= FLASH_BASE && ((addr - FLASH_BASE) as usize) + 2 <= self.flash.len() {
            let o = (addr - FLASH_BASE) as usize;
            return Ok(u16::from_be_bytes([self.flash[o], self.flash[o + 1]]));
        }
        if addr >= CAL_BASE && ((addr - CAL_BASE) as usize) + 2 <= self.cal.len() {
            let o = (addr - CAL_BASE) as usize;
            return Ok(u16::from_be_bytes([self.cal[o], self.cal[o + 1]]));
        }
        let b0 = self.read_u8(addr)?;
        let b1 = self.read_u8(addr.wrapping_add(1))?;
        Ok(u16::from_be_bytes([b0, b1]))
    }

    #[inline]
    pub fn write_u16(&mut self, addr: u32, val: u16) -> Result<(), MemError> {
        let bytes = val.to_be_bytes();
        if addr >= RAM_BASE && ((addr - RAM_BASE) as usize) + 2 <= self.ram.len() {
            let o = (addr - RAM_BASE) as usize;
            self.ram[o] = bytes[0];
            self.ram[o + 1] = bytes[1];
            return Ok(());
        }
        self.write_u8(addr, bytes[0])?;
        self.write_u8(addr.wrapping_add(1), bytes[1])?;
        Ok(())
    }

    #[inline]
    pub fn read_u32(&mut self, addr: u32) -> Result<u32, MemError> {
        if addr >= HPI_BASE && addr < HPI_BASE + HPI_SIZE {
            if let Some(hpi) = self.hpi.as_mut() {
                return hpi.mmio_read_u32(addr - HPI_BASE);
            }
        }
        if addr >= RAM_BASE && ((addr - RAM_BASE) as usize) + 4 <= self.ram.len() {
            let o = (addr - RAM_BASE) as usize;
            return Ok(u32::from_be_bytes([
                self.ram[o],
                self.ram[o + 1],
                self.ram[o + 2],
                self.ram[o + 3],
            ]));
        }
        if addr >= FLASH_BASE && ((addr - FLASH_BASE) as usize) + 4 <= self.flash.len() {
            let o = (addr - FLASH_BASE) as usize;
            return Ok(u32::from_be_bytes([
                self.flash[o],
                self.flash[o + 1],
                self.flash[o + 2],
                self.flash[o + 3],
            ]));
        }
        if addr >= CAL_BASE && ((addr - CAL_BASE) as usize) + 4 <= self.cal.len() {
            let o = (addr - CAL_BASE) as usize;
            return Ok(u32::from_be_bytes([
                self.cal[o],
                self.cal[o + 1],
                self.cal[o + 2],
                self.cal[o + 3],
            ]));
        }
        let b0 = self.read_u8(addr)?;
        let b1 = self.read_u8(addr.wrapping_add(1))?;
        let b2 = self.read_u8(addr.wrapping_add(2))?;
        let b3 = self.read_u8(addr.wrapping_add(3))?;
        Ok(u32::from_be_bytes([b0, b1, b2, b3]))
    }

    #[inline]
    pub fn write_u32(&mut self, addr: u32, val: u32) -> Result<(), MemError> {
        if addr >= HPI_BASE && addr < HPI_BASE + HPI_SIZE {
            if let Some(hpi) = self.hpi.as_mut() {
                return hpi.mmio_write_u32(addr - HPI_BASE, val);
            }
        }
        let bytes = val.to_be_bytes();
        if addr >= RAM_BASE && ((addr - RAM_BASE) as usize) + 4 <= self.ram.len() {
            let o = (addr - RAM_BASE) as usize;
            self.ram[o..o + 4].copy_from_slice(&bytes);
            return Ok(());
        }
        for i in 0..4u32 {
            self.write_u8(addr.wrapping_add(i), bytes[i as usize])?;
        }
        Ok(())
    }

    #[inline]
    pub fn fetch_u32(&self, pc: u32) -> Result<u32, MemError> {
        if pc & 3 != 0 {
            return Err(MemError::UnalignedAccess { addr: pc, size: 4 });
        }
        if pc >= FLASH_BASE && ((pc - FLASH_BASE) as usize) + 4 <= self.flash.len() {
            let o = (pc - FLASH_BASE) as usize;
            return Ok(u32::from_be_bytes([
                self.flash[o],
                self.flash[o + 1],
                self.flash[o + 2],
                self.flash[o + 3],
            ]));
        }
        if pc >= RAM_BASE && ((pc - RAM_BASE) as usize) + 4 <= self.ram.len() {
            let o = (pc - RAM_BASE) as usize;
            return Ok(u32::from_be_bytes([
                self.ram[o],
                self.ram[o + 1],
                self.ram[o + 2],
                self.ram[o + 3],
            ]));
        }
        Err(MemError::UnmappedRead { addr: pc, size: 4 })
    }

    pub fn read_f32(&mut self, addr: u32) -> Result<f32, MemError> {
        Ok(f32::from_bits(self.read_u32(addr)?))
    }

    pub fn write_f32(&mut self, addr: u32, val: f32) -> Result<(), MemError> {
        self.write_u32(addr, val.to_bits())
    }

    pub fn read_bytes(&mut self, addr: u32, len: usize) -> Result<Vec<u8>, MemError> {
        let mut out = Vec::with_capacity(len);
        for i in 0..len {
            out.push(self.read_u8(addr.wrapping_add(i as u32))?);
        }
        Ok(out)
    }

    pub fn write_bytes(&mut self, addr: u32, data: &[u8]) -> Result<(), MemError> {
        for (i, &b) in data.iter().enumerate() {
            self.write_u8(addr.wrapping_add(i as u32), b)?;
        }
        Ok(())
    }
}

impl Default for MemoryBus {
    fn default() -> Self {
        Self::new()
    }
}
