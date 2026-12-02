;******************************************************************************
;* G3 TMS320C6x C/C++ Codegen                                      PC v8.3.12 *
;* Date/Time created: Tue Dec  1 22:59:16 2026                                *
;******************************************************************************
	.compiler_opts --abi=eabi --array_alignment=8 --c64p_l1d_workaround=off --endian=little --hll_source=on --long_precision_bits=32 --mem_model:code=near --mem_model:const=far --mem_model:data=far --object_format=elf --silicon_version=6500 --symdebug:dwarf --symdebug:dwarf_version=3 

;******************************************************************************
;* GLOBAL FILE PARAMETERS                                                     *
;*                                                                            *
;*   Architecture      : TMS320C64x+                                          *
;*   Optimization      : Enabled at level 2                                   *
;*   Optimizing for    : Speed                                                *
;*                       Based on options: -o2, no -ms                        *
;*   Endian            : Little                                               *
;*   Interrupt Thrshld : Disabled                                             *
;*   Data Access Model : Far                                                  *
;*   Pipelining        : Disabled                                             *
;*   Memory Aliases    : Presume are aliases (pessimistic)                    *
;*   Debug Info        : DWARF Debug                                          *
;*                                                                            *
;******************************************************************************

	.asg	A15, FP
	.asg	B14, DP
	.asg	B15, SP
	.global	$bss


$C$DW$CU	.dwtag  DW_TAG_compile_unit
	.dwattr $C$DW$CU, DW_AT_name("D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_dsp.c")
	.dwattr $C$DW$CU, DW_AT_producer("TI G3 TMS320C6x C/C++ Codegen PC v8.3.12 Copyright (c) 1996-2018 Texas Instruments Incorporated")
	.dwattr $C$DW$CU, DW_AT_TI_version(0x01)
	.dwattr $C$DW$CU, DW_AT_comp_dir("D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\build")
	.sect	".const:tpf_r1_thr_bits"
	.align	8
	.elfsym	tpf_r1_thr_bits,SYM_SIZE(32)
tpf_r1_thr_bits:
	.bits		0x41855555,32
			; tpf_r1_thr_bits[0] @ 0
	.bits		0x419b8e39,32
			; tpf_r1_thr_bits[1] @ 32
	.bits		0x41b1c71c,32
			; tpf_r1_thr_bits[2] @ 64
	.bits		0x41c80000,32
			; tpf_r1_thr_bits[3] @ 96
	.bits		0x41de38e4,32
			; tpf_r1_thr_bits[4] @ 128
	.bits		0x41f471c7,32
			; tpf_r1_thr_bits[5] @ 160
	.bits		0x42055555,32
			; tpf_r1_thr_bits[6] @ 192
	.bits		0x421071c7,32
			; tpf_r1_thr_bits[7] @ 224

$C$DW$1	.dwtag  DW_TAG_variable
	.dwattr $C$DW$1, DW_AT_name("tpf_r1_thr_bits")
	.dwattr $C$DW$1, DW_AT_TI_symbol_name("tpf_r1_thr_bits")
	.dwattr $C$DW$1, DW_AT_type(*$C$DW$T$159)
	.dwattr $C$DW$1, DW_AT_location[DW_OP_addr tpf_r1_thr_bits]
	.dwattr $C$DW$1, DW_AT_decl_file("D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h")
	.dwattr $C$DW$1, DW_AT_decl_line(0x5f)
	.dwattr $C$DW$1, DW_AT_decl_column(0x17)

;	D:\tools_dl\ti-cgt-c6000\ti-cgt-c6000_8.3.12\bin\opt6x.exe C:\\Users\\vbazs\\AppData\\Local\\Temp\\{D3509BED-E237-4BA7-8D8E-750322779847} C:\\Users\\vbazs\\AppData\\Local\\Temp\\{1DA37572-E74E-400F-99F1-C76271217B98} 
	.sect	".text"
	.clink

$C$DW$2	.dwtag  DW_TAG_subprogram
	.dwattr $C$DW$2, DW_AT_name("tpf_run")
	.dwattr $C$DW$2, DW_AT_low_pc(tpf_run)
	.dwattr $C$DW$2, DW_AT_high_pc(0x00)
	.dwattr $C$DW$2, DW_AT_TI_symbol_name("tpf_run")
	.dwattr $C$DW$2, DW_AT_TI_begin_file("D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_dsp.c")
	.dwattr $C$DW$2, DW_AT_TI_begin_line(0x26)
	.dwattr $C$DW$2, DW_AT_TI_begin_column(0x0d)
	.dwattr $C$DW$2, DW_AT_decl_file("D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_dsp.c")
	.dwattr $C$DW$2, DW_AT_decl_line(0x26)
	.dwattr $C$DW$2, DW_AT_decl_column(0x0d)
	.dwattr $C$DW$2, DW_AT_TI_max_frame_size(0x08)
	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_dsp.c",line 39,column 1,is_stmt,address tpf_run,isa 0

	.dwfde $C$DW$CIE, tpf_run
$C$DW$3	.dwtag  DW_TAG_formal_parameter
	.dwattr $C$DW$3, DW_AT_name("tbl")
	.dwattr $C$DW$3, DW_AT_TI_symbol_name("tbl")
	.dwattr $C$DW$3, DW_AT_type(*$C$DW$T$52)
	.dwattr $C$DW$3, DW_AT_location[DW_OP_reg4]

$C$DW$4	.dwtag  DW_TAG_formal_parameter
	.dwattr $C$DW$4, DW_AT_name("ts")
	.dwattr $C$DW$4, DW_AT_TI_symbol_name("ts")
	.dwattr $C$DW$4, DW_AT_type(*$C$DW$T$52)
	.dwattr $C$DW$4, DW_AT_location[DW_OP_reg20]


;******************************************************************************
;* FUNCTION NAME: tpf_run                                                     *
;*                                                                            *
;*   Regs Modified     : A0,A1,A2,A3,A4,A5,A6,A7,A8,A9,A16,A17,A18,A19,A20,   *
;*                           A21,A22,A23,A24,A25,A26,A27,A28,A29,A30,A31,B0,  *
;*                           B1,B2,B3,B4,B5,B6,B7,B8,B9,B16,B17,B18,B19,B20,  *
;*                           B21,B22,B23,B24,B25,B26,B27,B28,B29,B30,B31      *
;*   Regs Used         : A0,A1,A2,A3,A4,A5,A6,A7,A8,A9,A16,A17,A18,A19,A20,   *
;*                           A21,A22,A23,A24,A25,A26,A27,A28,A29,A30,A31,B0,  *
;*                           B1,B2,B3,B4,B5,B6,B7,B8,B9,DP,SP,B16,B17,B18,B19,*
;*                           B20,B21,B22,B23,B24,B25,B26,B27,B28,B29,B30,B31  *
;*   Local Frame Size  : 0 Args + 0 Auto + 4 Save = 4 byte                    *
;******************************************************************************
tpf_run:
;** --------------------------------------------------------------------------*
$C$DW$5	.dwtag  DW_TAG_variable
	.dwattr $C$DW$5, DW_AT_name("i")
	.dwattr $C$DW$5, DW_AT_TI_symbol_name("i")
	.dwattr $C$DW$5, DW_AT_type(*$C$DW$T$32)
	.dwattr $C$DW$5, DW_AT_location[DW_OP_reg22]

$C$DW$6	.dwtag  DW_TAG_variable
	.dwattr $C$DW$6, DW_AT_name("i")
	.dwattr $C$DW$6, DW_AT_TI_symbol_name("i")
	.dwattr $C$DW$6, DW_AT_type(*$C$DW$T$32)
	.dwattr $C$DW$6, DW_AT_location[DW_OP_regx 0x2a]

$C$DW$7	.dwtag  DW_TAG_variable
	.dwattr $C$DW$7, DW_AT_name("e")
	.dwattr $C$DW$7, DW_AT_TI_symbol_name("e")
	.dwattr $C$DW$7, DW_AT_type(*$C$DW$T$32)
	.dwattr $C$DW$7, DW_AT_location[DW_OP_reg22]

$C$DW$8	.dwtag  DW_TAG_variable
	.dwattr $C$DW$8, DW_AT_name("e")
	.dwattr $C$DW$8, DW_AT_TI_symbol_name("e")
	.dwattr $C$DW$8, DW_AT_type(*$C$DW$T$32)
	.dwattr $C$DW$8, DW_AT_location[DW_OP_reg5]

$C$DW$9	.dwtag  DW_TAG_variable
	.dwattr $C$DW$9, DW_AT_name("e")
	.dwattr $C$DW$9, DW_AT_TI_symbol_name("e")
	.dwattr $C$DW$9, DW_AT_type(*$C$DW$T$32)
	.dwattr $C$DW$9, DW_AT_location[DW_OP_reg5]

$C$DW$10	.dwtag  DW_TAG_variable
	.dwattr $C$DW$10, DW_AT_name("ts")
	.dwattr $C$DW$10, DW_AT_TI_symbol_name("ts")
	.dwattr $C$DW$10, DW_AT_type(*$C$DW$T$158)
	.dwattr $C$DW$10, DW_AT_location[DW_OP_reg20]

$C$DW$11	.dwtag  DW_TAG_variable
	.dwattr $C$DW$11, DW_AT_name("tbl")
	.dwattr $C$DW$11, DW_AT_TI_symbol_name("tbl")
	.dwattr $C$DW$11, DW_AT_type(*$C$DW$T$158)
	.dwattr $C$DW$11, DW_AT_location[DW_OP_reg24]

$C$DW$12	.dwtag  DW_TAG_variable
	.dwattr $C$DW$12, DW_AT_name("tm")
	.dwattr $C$DW$12, DW_AT_TI_symbol_name("tm")
	.dwattr $C$DW$12, DW_AT_type(*$C$DW$T$47)
	.dwattr $C$DW$12, DW_AT_location[DW_OP_regx 0x25]

$C$DW$13	.dwtag  DW_TAG_variable
	.dwattr $C$DW$13, DW_AT_name("v_valid")
	.dwattr $C$DW$13, DW_AT_TI_symbol_name("v_valid")
	.dwattr $C$DW$13, DW_AT_type(*$C$DW$T$32)
	.dwattr $C$DW$13, DW_AT_location[DW_OP_reg25]

$C$DW$14	.dwtag  DW_TAG_variable
	.dwattr $C$DW$14, DW_AT_name("v_bits")
	.dwattr $C$DW$14, DW_AT_TI_symbol_name("v_bits")
	.dwattr $C$DW$14, DW_AT_type(*$C$DW$T$32)
	.dwattr $C$DW$14, DW_AT_location[DW_OP_regx 0x28]

$C$DW$15	.dwtag  DW_TAG_variable
	.dwattr $C$DW$15, DW_AT_name("tm")
	.dwattr $C$DW$15, DW_AT_TI_symbol_name("tm")
	.dwattr $C$DW$15, DW_AT_type(*$C$DW$T$47)
	.dwattr $C$DW$15, DW_AT_location[DW_OP_reg4]

$C$DW$16	.dwtag  DW_TAG_variable
	.dwattr $C$DW$16, DW_AT_name("st")
	.dwattr $C$DW$16, DW_AT_TI_symbol_name("st")
	.dwattr $C$DW$16, DW_AT_type(*$C$DW$T$44)
	.dwattr $C$DW$16, DW_AT_location[DW_OP_regx 0x37]

$C$DW$17	.dwtag  DW_TAG_variable
	.dwattr $C$DW$17, DW_AT_name("out")
	.dwattr $C$DW$17, DW_AT_TI_symbol_name("out")
	.dwattr $C$DW$17, DW_AT_type(*$C$DW$T$156)
	.dwattr $C$DW$17, DW_AT_location[DW_OP_reg9]

$C$DW$18	.dwtag  DW_TAG_variable
	.dwattr $C$DW$18, DW_AT_name("j")
	.dwattr $C$DW$18, DW_AT_TI_symbol_name("j")
	.dwattr $C$DW$18, DW_AT_type(*$C$DW$T$32)
	.dwattr $C$DW$18, DW_AT_location[DW_OP_regx 0x2a]

$C$DW$19	.dwtag  DW_TAG_variable
	.dwattr $C$DW$19, DW_AT_name("n")
	.dwattr $C$DW$19, DW_AT_TI_symbol_name("n")
	.dwattr $C$DW$19, DW_AT_type(*$C$DW$T$32)
	.dwattr $C$DW$19, DW_AT_location[DW_OP_reg16]

$C$DW$20	.dwtag  DW_TAG_variable
	.dwattr $C$DW$20, DW_AT_name("cls")
	.dwattr $C$DW$20, DW_AT_TI_symbol_name("cls")
	.dwattr $C$DW$20, DW_AT_type(*$C$DW$T$32)
	.dwattr $C$DW$20, DW_AT_location[DW_OP_regx 0x2d]

$C$DW$21	.dwtag  DW_TAG_variable
	.dwattr $C$DW$21, DW_AT_name("streak")
	.dwattr $C$DW$21, DW_AT_TI_symbol_name("streak")
	.dwattr $C$DW$21, DW_AT_type(*$C$DW$T$32)
	.dwattr $C$DW$21, DW_AT_location[DW_OP_reg22]

$C$DW$22	.dwtag  DW_TAG_variable
	.dwattr $C$DW$22, DW_AT_name("need")
	.dwattr $C$DW$22, DW_AT_TI_symbol_name("need")
	.dwattr $C$DW$22, DW_AT_type(*$C$DW$T$32)
	.dwattr $C$DW$22, DW_AT_location[DW_OP_reg21]

$C$DW$23	.dwtag  DW_TAG_variable
	.dwattr $C$DW$23, DW_AT_name("keep_mask")
	.dwattr $C$DW$23, DW_AT_TI_symbol_name("keep_mask")
	.dwattr $C$DW$23, DW_AT_type(*$C$DW$T$32)
	.dwattr $C$DW$23, DW_AT_location[DW_OP_regx 0x3d]

$C$DW$24	.dwtag  DW_TAG_variable
	.dwattr $C$DW$24, DW_AT_name("unconf")
	.dwattr $C$DW$24, DW_AT_TI_symbol_name("unconf")
	.dwattr $C$DW$24, DW_AT_type(*$C$DW$T$32)
	.dwattr $C$DW$24, DW_AT_location[DW_OP_regx 0x38]

$C$DW$25	.dwtag  DW_TAG_variable
	.dwattr $C$DW$25, DW_AT_name("id")
	.dwattr $C$DW$25, DW_AT_TI_symbol_name("id")
	.dwattr $C$DW$25, DW_AT_type(*$C$DW$T$30)
	.dwattr $C$DW$25, DW_AT_location[DW_OP_reg22]

$C$DW$26	.dwtag  DW_TAG_variable
	.dwattr $C$DW$26, DW_AT_name("code")
	.dwattr $C$DW$26, DW_AT_TI_symbol_name("code")
	.dwattr $C$DW$26, DW_AT_type(*$C$DW$T$30)
	.dwattr $C$DW$26, DW_AT_location[DW_OP_reg25]

$C$DW$27	.dwtag  DW_TAG_variable
	.dwattr $C$DW$27, DW_AT_name("suppl")
	.dwattr $C$DW$27, DW_AT_TI_symbol_name("suppl")
	.dwattr $C$DW$27, DW_AT_type(*$C$DW$T$30)
	.dwattr $C$DW$27, DW_AT_location[DW_OP_regx 0x41]

$C$DW$28	.dwtag  DW_TAG_variable
	.dwattr $C$DW$28, DW_AT_name("limit")
	.dwattr $C$DW$28, DW_AT_TI_symbol_name("limit")
	.dwattr $C$DW$28, DW_AT_type(*$C$DW$T$30)
	.dwattr $C$DW$28, DW_AT_location[DW_OP_regx 0x29]

$C$DW$29	.dwtag  DW_TAG_variable
	.dwattr $C$DW$29, DW_AT_name("snap_limit")
	.dwattr $C$DW$29, DW_AT_TI_symbol_name("snap_limit")
	.dwattr $C$DW$29, DW_AT_type(*$C$DW$T$30)
	.dwattr $C$DW$29, DW_AT_location[DW_OP_regx 0x3a]

$C$DW$30	.dwtag  DW_TAG_variable
	.dwattr $C$DW$30, DW_AT_name("new_min")
	.dwattr $C$DW$30, DW_AT_TI_symbol_name("new_min")
	.dwattr $C$DW$30, DW_AT_type(*$C$DW$T$30)
	.dwattr $C$DW$30, DW_AT_location[DW_OP_regx 0x26]

$C$DW$31	.dwtag  DW_TAG_variable
	.dwattr $C$DW$31, DW_AT_name("reset")
	.dwattr $C$DW$31, DW_AT_TI_symbol_name("reset")
	.dwattr $C$DW$31, DW_AT_type(*$C$DW$T$30)
	.dwattr $C$DW$31, DW_AT_location[DW_OP_reg3]

$C$DW$32	.dwtag  DW_TAG_variable
	.dwattr $C$DW$32, DW_AT_name("v_ok")
	.dwattr $C$DW$32, DW_AT_TI_symbol_name("v_ok")
	.dwattr $C$DW$32, DW_AT_type(*$C$DW$T$10)
	.dwattr $C$DW$32, DW_AT_location[DW_OP_regx 0x3f]

$C$DW$33	.dwtag  DW_TAG_variable
	.dwattr $C$DW$33, DW_AT_name("tm")
	.dwattr $C$DW$33, DW_AT_TI_symbol_name("tm")
	.dwattr $C$DW$33, DW_AT_type(*$C$DW$T$47)
	.dwattr $C$DW$33, DW_AT_location[DW_OP_reg4]

$C$DW$34	.dwtag  DW_TAG_variable
	.dwattr $C$DW$34, DW_AT_name("st")
	.dwattr $C$DW$34, DW_AT_TI_symbol_name("st")
	.dwattr $C$DW$34, DW_AT_type(*$C$DW$T$44)
	.dwattr $C$DW$34, DW_AT_location[DW_OP_regx 0x37]

$C$DW$35	.dwtag  DW_TAG_variable
	.dwattr $C$DW$35, DW_AT_name("code")
	.dwattr $C$DW$35, DW_AT_TI_symbol_name("code")
	.dwattr $C$DW$35, DW_AT_type(*$C$DW$T$30)
	.dwattr $C$DW$35, DW_AT_location[DW_OP_reg25]

$C$DW$36	.dwtag  DW_TAG_variable
	.dwattr $C$DW$36, DW_AT_name("d")
	.dwattr $C$DW$36, DW_AT_TI_symbol_name("d")
	.dwattr $C$DW$36, DW_AT_type(*$C$DW$T$30)
	.dwattr $C$DW$36, DW_AT_location[DW_OP_reg21]

$C$DW$37	.dwtag  DW_TAG_variable
	.dwattr $C$DW$37, DW_AT_name("code")
	.dwattr $C$DW$37, DW_AT_TI_symbol_name("code")
	.dwattr $C$DW$37, DW_AT_type(*$C$DW$T$30)
	.dwattr $C$DW$37, DW_AT_location[DW_OP_reg25]

$C$DW$38	.dwtag  DW_TAG_variable
	.dwattr $C$DW$38, DW_AT_name("id")
	.dwattr $C$DW$38, DW_AT_TI_symbol_name("id")
	.dwattr $C$DW$38, DW_AT_type(*$C$DW$T$30)
	.dwattr $C$DW$38, DW_AT_location[DW_OP_regx 0x35]

$C$DW$39	.dwtag  DW_TAG_variable
	.dwattr $C$DW$39, DW_AT_name("st")
	.dwattr $C$DW$39, DW_AT_TI_symbol_name("st")
	.dwattr $C$DW$39, DW_AT_type(*$C$DW$T$44)
	.dwattr $C$DW$39, DW_AT_location[DW_OP_regx 0x37]

$C$DW$40	.dwtag  DW_TAG_variable
	.dwattr $C$DW$40, DW_AT_name("victim")
	.dwattr $C$DW$40, DW_AT_TI_symbol_name("victim")
	.dwattr $C$DW$40, DW_AT_type(*$C$DW$T$32)
	.dwattr $C$DW$40, DW_AT_location[DW_OP_reg21]

$C$DW$41	.dwtag  DW_TAG_variable
	.dwattr $C$DW$41, DW_AT_name("oldest_age")
	.dwattr $C$DW$41, DW_AT_TI_symbol_name("oldest_age")
	.dwattr $C$DW$41, DW_AT_type(*$C$DW$T$32)
	.dwattr $C$DW$41, DW_AT_location[DW_OP_regx 0x27]

$C$DW$42	.dwtag  DW_TAG_variable
	.dwattr $C$DW$42, DW_AT_name("h")
	.dwattr $C$DW$42, DW_AT_TI_symbol_name("h")
	.dwattr $C$DW$42, DW_AT_type(*$C$DW$T$41)
	.dwattr $C$DW$42, DW_AT_location[DW_OP_reg23]

	.dwcfi	cfa_offset, 0
	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 174,column 5,is_stmt,isa 0

           MVKL    .S2     0x80c80400,B18    ; [B_Sb64P] |174| 
||         MVKL    .S1     0x54504631,A3     ; [A_S64P] |174| 
||         ZERO    .L1     A6                ; [A_L64P] 
||         ZERO    .L2     B17               ; [B_L64P] 
||         ZERO    .D2     B16               ; [B_D64P] 

           MVKH    .S2     0x80c80400,B18    ; [B_Sb64P] |174| 
||         MVKH    .S1     0x54504631,A3     ; [A_S64P] |174| 

           LDW     .D2T2   *B18(0),B8        ; [B_D64P] |174| 
||         ADD     .L2     4,B18,B5          ; [B_L64P] 
||         MVKL    .S2     0xabafb9ce,B7     ; [B_Sb64P] |174| 
||         MVK     .S1     16,A0             ; [A_S64P] |179| 

           LDW     .D2T2   *B5(0),B6         ; [B_D64P] |174| 
||         MVKL    .S2     0x80a54b94,B5     ; [B_Sb64P] |199| 

	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 199,column 1,is_stmt,isa 0
           MVKH    .S2     0x80a54b94,B5     ; [B_Sb64P] |199| 
	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 174,column 5,is_stmt,isa 0
           MVKH    .S2     0xabafb9ce,B7     ; [B_Sb64P] |174| 
	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 199,column 1,is_stmt,isa 0
           LDW     .D2T1   *B5(0),A19        ; [B_D64P] |199| 
	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 174,column 5,is_stmt,isa 0

           CMPEQ   .L2X    B8,A3,B9          ; [B_L64P] |174| 
||         MV      .L1X    B7,A5             ; [A_L64P] |174| 

	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_dsp.c",line 39,column 1,is_stmt,isa 0

           MV      .L2X    A4,B8             ; [B_L64P] |39| 
||         MVK     .S1     28,A4             ; [A_S64P] 

	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 174,column 5,is_stmt,isa 0

           ADD     .L1X    A4,B5,A4          ; [A_L64P] 
||         CMPEQ   .L2     B6,B7,B5          ; [B_L64P] |174| 
||         ZERO    .S2     B6                ; [B_Sb64P] 
||         ZERO    .D2     B7                ; [B_D64P] 

	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 199,column 1,is_stmt,isa 0

           AND     .L2     B9,B5,B0          ; [B_L64P] 
||         LDW     .D1T2   *A4(0),B9         ; [A_D64P] |199| 
||         ZERO    .L1     A4                ; [A_L64P] 
||         ADD     .D2     B18,16,B5         ; [B_D64P] 

	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 174,column 5,is_stmt,isa 0

   [ B0]   BNOP            $C$L2,2           ; [] |174| 
|| [!B0]   STW     .D2T1   A6,*B18(12)       ; [B_D64P] |178| 

	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 177,column 9,is_stmt,isa 0
   [!B0]   STW     .D2T1   A4,*B18(8)        ; [B_D64P] |177| 
	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 176,column 9,is_stmt,isa 0
   [!B0]   STW     .D2T1   A5,*B18(4)        ; [B_D64P] |176| 
	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 175,column 9,is_stmt,isa 0
   [!B0]   STW     .D2T1   A3,*B18(0)        ; [B_D64P] |175| 
	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 174,column 5,is_stmt,isa 0
           ; BRANCHCC OCCURS {$C$L2}         ; [] |174| 
;** --------------------------------------------------------------------------*
;**   BEGIN LOOP $C$L1
;** --------------------------------------------------------------------------*
$C$L1:    
	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 179,column 21,is_stmt,isa 0

           SUB     .L1     A0,1,A0           ; [A_L64P] |179| 
||         STDW    .D2T2   B7:B6,*B5(0)      ; [B_D64P] |180| 

   [ A0]   BNOP            $C$L1,5           ; [] |179| 
||         STDW    .D2T2   B17:B16,*B5(8)    ; [B_D64P] |181| 
||         ADDK    .S2     16,B5             ; [B_Sb64P] |179| 

           ; BRANCHCC OCCURS {$C$L1}         ; [] |179| 
;** --------------------------------------------------------------------------*
$C$L2:    
	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 172,column 1,is_stmt,isa 0
           MVKL    .S1     0x80c80800,A4     ; [A_S64P] |172| 
           MVKH    .S1     0x80c80800,A4     ; [A_S64P] |172| 
	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 184,column 5,is_stmt,isa 0
           LDW     .D1T2   *A4(56),B5        ; [A_D64P] |184| 
           LDW     .D1T1   *A4(0),A5         ; [A_D64P] |184| 
           ZERO    .L2     B23               ; [B_L64P] |184| 
           SET     .S2     B23,16,16,B23     ; [B_Sb64P] |184| 
	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 186,column 21,is_stmt,isa 0
           MVK     .L1     8,A0              ; [A_L64P] |186| 
	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 184,column 5,is_stmt,isa 0
           CMPEQ   .L2     B5,B23,B5         ; [B_L64P] |184| 
           CMPEQ   .L1     A5,A3,A5          ; [A_L64P] |184| 
           AND     .L1X    A5,B5,A1          ; [A_L64P] 
   [ A1]   BNOP            $C$L4,4           ; [] |184| 
           MV      .L2X    A4,B5             ; [B_L64P] 
           ; BRANCHCC OCCURS {$C$L4}         ; [] |184| 
;** --------------------------------------------------------------------------*
;**   BEGIN LOOP $C$L3
;** --------------------------------------------------------------------------*
$C$L3:    
	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 186,column 21,is_stmt,isa 0

           SUB     .L1     A0,1,A0           ; [A_L64P] |186| 
||         STNDW   .D2T2   B7:B6,*B5(0)      ; [B_D64P] |186| 
||         ADD     .L2     8,B5,B5           ; [B_L64P] |186| 

   [ A0]   BNOP            $C$L3,4           ; [] |186| 
|| [!A0]   MV      .L1X    B23,A5            ; [A_L64P] |187| 
|| [!A0]   STW     .D1T1   A3,*A4(0)         ; [A_D64P] |187| 

	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 188,column 9,is_stmt,isa 0
   [!A0]   STW     .D1T1   A5,*A4(56)        ; [A_D64P] |188| 
	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 186,column 21,is_stmt,isa 0
           ; BRANCHCC OCCURS {$C$L3}         ; [] |186| 
;** --------------------------------------------------------------------------*
$C$L4:    
	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 199,column 1,is_stmt,isa 0

           ZERO    .L1     A9                ; [A_L64P] |199| 
||         LDW     .D1T1   *A4(4),A7         ; [A_D64P] |206| 
||         MVK     .S2     876,B7            ; [B_Sb64P] |210| 
||         ADD     .D2     B8,16,B16         ; [B_D64P] 
||         MV      .S1X    B8,A5             ; [A_S64P] 
||         ADD     .L2     8,B8,B5           ; [B_L64P] 

           MVKH    .S1     0x80c80000,A9     ; [A_S64P] |199| 
||         STW     .D1T1   A19,*A4(32)       ; [A_D64P] |207| 
||         MV      .L2     B17,B24           ; [B_L64P] |210| 
||         MV      .D2     B17,B19           ; [B_D64P] |210| 
||         MVK     .S2     219,B0            ; [B_Sb64P] 
||         MV      .L1     A4,A16            ; [A_L64P] 

	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 208,column 5,is_stmt,isa 0

           SUB     .L1X    A9,B8,A3          ; [A_L64P] |210| 
||         STW     .D1T2   B9,*A4(36)        ; [A_D64P] |208| 
||         MV      .S1     A9,A6             ; [A_S64P] 

	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 210,column 17,is_stmt,isa 0

           SUB     .L2X    B8,A9,B6          ; [B_L64P] |210| 
||         CMPLT   .L1X    A3,B7,A3          ; [A_L64P] |210| 

           CMPLT   .L2     B6,B7,B7          ; [B_L64P] |210| 
	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 206,column 5,is_stmt,isa 0

           ADD     .L1     1,A7,A17          ; [A_L64P] |206| 
||         AND     .L2X    B7,A3,B1          ; [B_L64P] |210| 
||         MV      .S1X    B16,A7            ; [A_S64P] 

           STW     .D1T1   A17,*A4(4)        ; [A_D64P] |206| 
|| [!B1]   B       .S2     $C$L6             ; [B_Sb64P] |210| 
||         MV      .L1X    B17,A17           ; [A_L64P] |206| 

   [ B1]   LDW     .D1T1   *A5++(4),A7       ; [A_D64P] |210| 
||         MV      .L1X    B17,A3            ; [A_L64P] |206| 

	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 210,column 41,is_stmt,isa 0
   [!B1]   LDNDW   .D2T2   *B8(0),B17:B16    ; [B_D64P] |210| 
           MVK     .S1     54,A0             ; [A_S64P] 
           ADD     .D1     A9,16,A8          ; [A_D64P] 
           ADD     .L2X    8,A9,B6           ; [B_L64P] 
	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 210,column 17,is_stmt,isa 0
           ; BRANCHCC OCCURS {$C$L6}         ; [] |210| 
;** --------------------------------------------------------------------------*
;**   BEGIN LOOP $C$L5
;** --------------------------------------------------------------------------*
$C$L5:    

           SUB     .L2     B0,1,B0           ; [B_L64P] |210| 
||         STW     .D1T1   A7,*A6++(4)       ; [A_D64P] |210| 

   [ B0]   B       .S2     $C$L5             ; [B_Sb64P] |210| 
|| [ B0]   LDW     .D1T1   *A5++(4),A7       ; [A_D64P] |210| 

   [!B0]   BNOP            $C$L8,4           ; [] |210| 
           ; BRANCHCC OCCURS {$C$L5}         ; [] |210| 
;** --------------------------------------------------------------------------*
	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 212,column 5,is_stmt,isa 0

           LDW     .D2T2   *B8(0),B0         ; [B_D64P] |212| 
||         MVKL    .S2     0x42a6999a,B5     ; [B_Sb64P] |222| 
||         SHRU    .S1     A19,31,A5         ; [A_S64P] |222| 
||         CMPEQ   .L2     B9,1,B31          ; [B_L64P] |222| 

	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 210,column 17,is_stmt,isa 0
           ; BRANCH OCCURS {$C$L8}           ; [] |210| 
;** --------------------------------------------------------------------------*
$C$L6:    
           NOP             1                 ; [A_L64P] 
	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 210,column 41,is_stmt,isa 0
           STNDW   .D1T2   B17:B16,*A9(0)    ; [A_D64P] |210| 
;** --------------------------------------------------------------------------*
;**   BEGIN LOOP $C$L7
;** --------------------------------------------------------------------------*
$C$L7:    
           LDNDW   .D2T2   *B5(0),B17:B16    ; [B_D64P] |210| 
           NOP             4                 ; [A_L64P] 
;** --------------------------------------------------------------------------*
	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 210,column 17,is_stmt,isa 0

           SUB     .L1     A0,1,A0           ; [A_L64P] |210| 
||         STNDW   .D2T2   B17:B16,*B6(0)    ; [B_D64P] |210| 
||         ADDK    .S2     16,B5             ; [B_Sb64P] |210| 

   [ A0]   BNOP            $C$L7,3           ; [] |210| 
||         LDNDW   .D1T1   *A7(0),A21:A20    ; [A_D64P] |210| 
||         ADDK    .S1     16,A7             ; [A_S64P] |210| 

	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 210,column 36,is_stmt,isa 0
           ADDK    .S2     16,B6             ; [B_Sb64P] |210| 

           STNDW   .D1T1   A21:A20,*A8(0)    ; [A_D64P] |210| 
||         ADDK    .S1     16,A8             ; [A_S64P] |210| 

	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 210,column 17,is_stmt,isa 0
           ; BRANCHCC OCCURS {$C$L7}         ; [] |210| 
;** --------------------------------------------------------------------------*
; Peeled loop iterations for unrolled loop:
	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 210,column 41,is_stmt,isa 0
           LDW     .D2T2   *B5(0),B5         ; [B_D64P] |210| 
	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 222,column 5,is_stmt,isa 0
           SHRU    .S1     A19,31,A5         ; [A_S64P] |222| 
           CMPEQ   .L2     B9,1,B31          ; [B_L64P] |222| 
           NOP             2                 ; [A_L64P] 
	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 210,column 41,is_stmt,isa 0
           STW     .D2T2   B5,*B6(0)         ; [B_D64P] |210| 
	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 212,column 5,is_stmt,isa 0

           LDW     .D2T2   *B8(0),B0         ; [B_D64P] |212| 
||         MVKL    .S2     0x42a6999a,B5     ; [B_Sb64P] |222| 

;** --------------------------------------------------------------------------*
$C$L8:    
	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 222,column 5,is_stmt,isa 0
           MVKH    .S2     0x42a6999a,B5     ; [B_Sb64P] |222| 
           XOR     .L2X    1,A5,B6           ; [B_L64P] |222| 

           CMPGTU  .L1X    A19,B5,A6         ; [A_L64P] |222| 
||         AND     .L2     B6,B31,B5         ; [B_L64P] |222| 

           XOR     .L1     1,A6,A5           ; [A_L64P] |222| 
	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 212,column 5,is_stmt,isa 0
           CMPGTU  .L2     B0,8,B1           ; [B_L64P] |212| 

   [ B1]   BNOP            $C$L35,4          ; [] |212| 
|| [ B1]   LDW     .D1T1   *A4(24),A3        ; [A_D64P] |214| 
||         AND     .L2X    A5,B5,B26         ; [B_L64P] |222| 

	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 214,column 9,is_stmt,isa 0
   [ B1]   ADD     .L1     1,A3,A3           ; [A_L64P] |214| 
	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 212,column 5,is_stmt,isa 0
           ; BRANCHCC OCCURS {$C$L35}        ; [] |212| 
;** --------------------------------------------------------------------------*
	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 220,column 5,is_stmt,isa 0

           LDW     .D2T2   *B18(8),B5        ; [B_D64P] |220| 
||         MVKL    .S1     0x43fe8,A26       ; [A_S64P] 
||         MVKL    .S2     0xfffbcfbc,B27    ; [B_Sb64P] 
||         MV      .L1X    B0,A22            ; [A_L64P] |226| 
||         MV      .D1     A3,A21            ; [A_D64P] 
||         MV      .L2     B8,B20            ; [B_L64P] 

	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 221,column 5,is_stmt,isa 0

   [!B0]   B       .S1     $C$L29            ; [A_S64P] |225| 
||         MVK     .S2     188,B25           ; [B_Sb64P] 
||         LDW     .D2T2   *B18(12),B21      ; [B_D64P] |221| 

           MVKL    .S1     0x43048,A27       ; [A_S64P] 
||         MVKH    .S2     0xfffbcfbc,B27    ; [B_Sb64P] 

           MVKH    .S1     0x43fe8,A26       ; [A_S64P] 
           MVKH    .S1     0x43048,A27       ; [A_S64P] 
	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 220,column 5,is_stmt,isa 0

           ADD     .L2     1,B5,B5           ; [B_L64P] |220| 
||         ADD     .S2X    B25,A26,B22       ; [B_Sb64P] 
||         MVK     .S1     3277,A25          ; [A_S64P] 

           STW     .D2T2   B5,*B18(8)        ; [B_D64P] |220| 
||         ADD     .L2X    B25,A27,B25       ; [B_L64P] 

	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 225,column 17,is_stmt,isa 0
           ; BRANCHCC OCCURS {$C$L29}        ; [] |225| 
;** --------------------------------------------------------------------------*
	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 112,column 5,is_stmt,isa 0

           LDW     .D2T2   *B20(36),B9       ; [B_D64P] |228| 
||         ZERO    .L1     A20               ; [A_L64P] |112| 

	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 227,column 9,is_stmt,isa 0
           LDNDW   .D2T2   *B20(4),B7:B6     ; [B_D64P] |227| 
;** --------------------------------------------------------------------------*
;**   BEGIN LOOP $C$L9
;** --------------------------------------------------------------------------*
$C$L9:    
	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 229,column 9,is_stmt,isa 0
           LDW     .D2T2   *B20(52),B28      ; [B_D64P] |229| 
           NOP             2                 ; [A_L64P] 
	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 113,column 5,is_stmt,isa 0

           CMPLT   .L2     B9,B25,B31        ; [B_L64P] |113| 
||         CMPGT   .L1X    B9,A27,A5         ; [A_L64P] |113| 

	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 230,column 41,is_stmt,isa 0
           CMPEQ   .L2     B7,1,B5           ; [B_L64P] |230| 

           AND     .L1X    A5,B31,A0         ; [A_L64P] 
||         XOR     .L2     1,B5,B7           ; [B_L64P] |230| 

	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 113,column 5,is_stmt,isa 0

   [ A0]   BNOP            $C$L13,1          ; [] |113| 
||         CMPGT   .L1X    B9,A26,A5         ; [A_L64P] |120| 
|| [!A0]   CMPLT   .L2     B9,B22,B5         ; [B_L64P] |120| 
||         ADD     .S2     B7,B19,B19        ; [B_Sb64P] |230| 

	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 114,column 9,is_stmt,isa 0

           AND     .L2X    A5,B5,B1          ; [B_L64P] 
||         ADD     .S2     B27,B9,B5         ; [B_Sb64P] |114| 

   [ A0]   ZERO    .L2     B1                ; [B_L64P] nullify predicate
	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 116,column 9,is_stmt,isa 0

   [ B1]   BNOP            $C$L11,1          ; [] |120| 
||         MPYLI   .M1X    A25,B5,A7:A6      ; [A_M64P] |116| 

	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 113,column 5,is_stmt,isa 0
           ; BRANCHCC OCCURS {$C$L13}        ; [] |113| 
;** --------------------------------------------------------------------------*
	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 126,column 5,is_stmt,isa 0

   [!B1]   MVKL    .S2     0x43eb8,B5        ; [B_Sb64P] |126| 
|| [ B1]   ADD     .L2X    -4,A26,B5         ; [B_L64P] 

	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 123,column 9,is_stmt,isa 0

   [!B1]   MVKH    .S2     0x43eb8,B5        ; [B_Sb64P] |126| 
|| [ B1]   SUB     .L2     B9,B5,B5          ; [B_L64P] |123| 

	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 126,column 5,is_stmt,isa 0

   [!B1]   ADD     .D2     1,B5,B7           ; [B_D64P] 
|| [!B1]   MVK     .S2     99,B29            ; [B_Sb64P] 
|| [!B1]   CMPEQ   .L2     B9,B5,B5          ; [B_L64P] |126| 

	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 123,column 9,is_stmt,isa 0

   [!B1]   ADD     .S2     B29,B7,B29        ; [B_Sb64P] 
|| [!B1]   CMPEQ   .L2     B9,B7,B7          ; [B_L64P] |126| 
|| [ B1]   MPYLI   .M1X    A25,B5,A7:A6      ; [A_M64P] |123| 

	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 120,column 5,is_stmt,isa 0
           ; BRANCHCC OCCURS {$C$L11}        ; [] |120| 
;** --------------------------------------------------------------------------*
	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 126,column 5,is_stmt,isa 0

           OR      .S2     B5,B7,B16         ; [B_Sb64P] 
||         CMPEQ   .L2     B9,B29,B5         ; [B_L64P] |126| 
||         ADD     .D2     1,B29,B7          ; [B_D64P] 

           OR      .S2     B16,B5,B7         ; [B_Sb64P] 
||         CMPEQ   .L2     B9,B7,B5          ; [B_L64P] |126| 

	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 128,column 5,is_stmt,isa 0

           OR      .L2     B7,B5,B1          ; [B_L64P] 
||         MVKL    .S2     0x44d90,B5        ; [B_Sb64P] |128| 

	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 126,column 5,is_stmt,isa 0

   [ B1]   B       .S1     $C$L12            ; [A_S64P] |126| 
||         MVKH    .S2     0x44d90,B5        ; [B_Sb64P] |128| 
||         MV      .L2     B1,B2             ; [B_L64P] guard predicate rewrite

	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 128,column 5,is_stmt,isa 0

           CMPEQ   .L2     B9,B5,B7          ; [B_L64P] |128| 
||         ADD     .S2     1,B5,B5           ; [B_Sb64P] 

           CMPEQ   .L2     B9,B5,B5          ; [B_L64P] |128| 
           OR      .L2     B7,B5,B1          ; [B_L64P] 
   [ B2]   ZERO    .L2     B1                ; [B_L64P] nullify predicate
   [ B1]   B       .S1     $C$L10            ; [A_S64P] |128| 
	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 126,column 5,is_stmt,isa 0
           ; BRANCHCC OCCURS {$C$L12}        ; [] |126| 
;** --------------------------------------------------------------------------*
	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 129,column 9,is_stmt,isa 0

   [!B1]   MVK     .S1     99,A7             ; [A_S64P] 
|| [!B1]   MVKL    .S2     0x445c0,B16       ; [B_Sb64P] |132| 
|| [ B1]   MVK     .L1     3,A24             ; [A_L64P] |129| 

	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 130,column 5,is_stmt,isa 0

   [!B1]   MVKL    .S1     0x43a08,A5        ; [A_S64P] |130| 
|| [!B1]   MVKH    .S2     0x445c0,B16       ; [B_Sb64P] |132| 

   [!B1]   MVKH    .S1     0x43a08,A5        ; [A_S64P] |130| 
|| [!B1]   ADD     .L2     1,B16,B29         ; [B_L64P] 
|| [!B1]   MVKL    .S2     0x43620,B5        ; [B_Sb64P] |130| 

   [!B1]   MVKH    .S2     0x43620,B5        ; [B_Sb64P] |130| 
	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 129,column 9,is_stmt,isa 0

   [!B1]   ADD     .L1X    A7,B29,A7         ; [A_L64P] 
|| [!B1]   CMPEQ   .L2     B9,B5,B7          ; [B_L64P] |130| 
|| [!B1]   ADD     .D2     1,B5,B5           ; [B_D64P] 
|| [ B1]   B       .S2     $C$L18            ; [B_Sb64P] |129| 

	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 128,column 5,is_stmt,isa 0
           ; BRANCHCC OCCURS {$C$L10}        ; [] |128| 
;** --------------------------------------------------------------------------*
	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 130,column 5,is_stmt,isa 0

           ADD     .D1     1,A5,A31          ; [A_D64P] 
||         CMPEQ   .L2     B9,B5,B5          ; [B_L64P] |130| 
||         MVKL    .S1     0x449a8,A6        ; [A_S64P] |132| 
||         CMPEQ   .L1X    B9,A7,A8          ; [A_L64P] |132| 

	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 132,column 5,is_stmt,isa 0

           OR      .S2     B7,B5,B7          ; [B_Sb64P] 
||         CMPEQ   .L2     B9,B16,B30        ; [B_L64P] |132| 
||         MVKH    .S1     0x449a8,A6        ; [A_S64P] |132| 

	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 130,column 5,is_stmt,isa 0

           CMPEQ   .L2X    B9,A5,B16         ; [B_L64P] |130| 
||         ADD     .L1     1,A7,A5           ; [A_L64P] 

	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 132,column 5,is_stmt,isa 0

           CMPEQ   .L2     B9,B29,B31        ; [B_L64P] |132| 
||         OR      .S2     B7,B16,B16        ; [B_Sb64P] 
||         CMPEQ   .L1X    B9,A5,A7          ; [A_L64P] |132| 
||         ADD     .S1     1,A6,A5           ; [A_S64P] 

	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 130,column 5,is_stmt,isa 0

           CMPEQ   .L2X    B9,A31,B5         ; [B_L64P] |130| 
||         OR      .S2     B31,B30,B7        ; [B_Sb64P] |132| 

	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 132,column 5,is_stmt,isa 0

           OR      .L2     B16,B5,B1         ; [B_L64P] 
||         OR      .S2X    A8,B7,B5          ; [B_Sb64P] |132| 

   [!B1]   B       .S2     $C$L16            ; [B_Sb64P] |134| 
|| [!B1]   CMPEQ   .L1X    B9,A6,A6          ; [A_L64P] |132| 
|| [ B1]   MVK     .S1     1,A0              ; [A_S64P] |132| 

	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 131,column 9,is_stmt,isa 0

   [!B1]   OR      .L1X    A7,B5,A5          ; [A_L64P] |132| 
||         CMPEQ   .L2X    B9,A5,B5          ; [B_L64P] |132| 
|| [ B1]   B       .S2     $C$L16            ; [B_Sb64P] |131| 

	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 132,column 5,is_stmt,isa 0
   [!B1]   OR      .L1     A6,A5,A5          ; [A_L64P] |132| 
   [!B1]   OR      .L1X    B5,A5,A0          ; [A_L64P] |132| 

   [!A0]   MV      .L1     A20,A24           ; [A_L64P] |132| 
|| [ B1]   MV      .S1     A20,A0            ; [A_S64P] |132| 

	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 134,column 9,is_stmt,isa 0
   [ A0]   MVK     .L1     5,A24             ; [A_L64P] |134| 
           ; BRANCHCC OCCURS {$C$L16}        ; [] |134| 
;** --------------------------------------------------------------------------*
	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 131,column 9,is_stmt,isa 0
           MVK     .L1     4,A24             ; [A_L64P] |131| 
           ; BRANCH OCCURS {$C$L16}          ; [] |131| 
;** --------------------------------------------------------------------------*
$C$L10:    
	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 233,column 9,is_stmt,isa 0
           CMPEQ   .L1     A24,0,A0          ; [A_L64P] |233| 
   [ A0]   ZERO    .L2     B1                ; [B_L64P] |233| 
   [!A0]   CMPGT   .L2     B6,0,B1           ; [B_L64P] |233| 
           NOP             2                 ; [A_L64P] 
	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 129,column 9,is_stmt,isa 0
           ; BRANCH OCCURS {$C$L18}          ; [] |129| 
;** --------------------------------------------------------------------------*
$C$L11:    
	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 123,column 9,is_stmt,isa 0
           MVK     .L1     5,A31             ; [A_L64P] |123| 
           NOP             2                 ; [A_L64P] 
           SHR     .S1     A6,14,A5          ; [A_S64P] |123| 
           MPYLI   .M1     A31,A5,A7:A6      ; [A_M64P] |123| 
           NOP             4                 ; [A_L64P] 
           SUB     .L2X    B5,A6,B5          ; [B_L64P] |123| 
           AND     .L2     -2,B5,B1          ; [B_L64P] |123| 

   [ B1]   B       .S1     $C$L14            ; [A_S64P] |123| 
|| [ B1]   MV      .L1     A20,A24           ; [A_L64P] 

	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 118,column 9,is_stmt,isa 0
   [ B1]   BNOP            $C$L17,4          ; [] |118| 
	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 123,column 9,is_stmt,isa 0
           ; BRANCHCC OCCURS {$C$L14}        ; [] |123| 
;** --------------------------------------------------------------------------*
$C$L12:    
	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 123,column 31,is_stmt,isa 0

           BNOP            $C$L18,2          ; [] |123| 
||         MVK     .L1     2,A24             ; [A_L64P] |123| 

	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 233,column 9,is_stmt,isa 0
           CMPEQ   .L1     A24,0,A0          ; [A_L64P] |233| 
   [ A0]   ZERO    .L2     B1                ; [B_L64P] |233| 
   [!A0]   CMPGT   .L2     B6,0,B1           ; [B_L64P] |233| 
	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 123,column 31,is_stmt,isa 0
           ; BRANCH OCCURS {$C$L18}          ; [] |123| 
;** --------------------------------------------------------------------------*
$C$L13:    
	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 116,column 9,is_stmt,isa 0
           MVK     .L1     5,A31             ; [A_L64P] |116| 
           NOP             1                 ; [A_L64P] 
           SHR     .S1     A6,14,A5          ; [A_S64P] |116| 
           MPYLI   .M1     A31,A5,A7:A6      ; [A_M64P] |116| 
           NOP             4                 ; [A_L64P] 
           CMPEQ   .L2X    B5,A6,B1          ; [B_L64P] |116| 
	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 117,column 9,is_stmt,isa 0

           SUB     .L2X    B5,A6,B7          ; [B_L64P] |117| 
||         MV      .S2     B1,B2             ; [B_Sb64P] guard predicate rewrite

	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 116,column 9,is_stmt,isa 0

   [ B1]   B       .S1     $C$L18            ; [A_S64P] |116| 
||         MV      .L1X    B1,A2             ; [A_L64P] |116| branch predicate copy

           MV      .L1X    B1,A0             ; [A_L64P] |116| branch predicate copy
||         CMPEQ   .L2     B7,1,B1           ; [B_L64P] |117| 

	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 116,column 23,is_stmt,isa 0

   [ B2]   ZERO    .L2     B1                ; [B_L64P] |117| nullify predicate
|| [ A0]   MVK     .L1     1,A24             ; [A_L64P] |116| 
|| [ A0]   MV      .S1X    B5,A20            ; [A_S64P] |116| 

	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 117,column 9,is_stmt,isa 0

   [ B1]   B       .S1     $C$L15            ; [A_S64P] |117| 
|| [ A2]   CMPEQ   .L1     A24,0,A0          ; [A_L64P] |233| 

	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 233,column 9,is_stmt,isa 0
   [ A0]   ZERO    .L2     B1                ; [B_L64P] |233| 
   [!A0]   CMPGT   .L2     B6,0,B1           ; [B_L64P] |233| 
	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 116,column 9,is_stmt,isa 0
           ; BRANCHCC OCCURS {$C$L18}        ; [] |116| 
;** --------------------------------------------------------------------------*
           NOP             3                 ; [A_L64P] 
	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 117,column 9,is_stmt,isa 0
           ; BRANCHCC OCCURS {$C$L15}        ; [] |117| 
;** --------------------------------------------------------------------------*
	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 118,column 9,is_stmt,isa 0

           BNOP            $C$L17,4          ; [] |118| 
||         MV      .L1     A20,A24           ; [A_L64P] 

;** --------------------------------------------------------------------------*
$C$L14:    
	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 233,column 9,is_stmt,isa 0
           CMPEQ   .L1     A24,0,A0          ; [A_L64P] |233| 
	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 118,column 9,is_stmt,isa 0
           ; BRANCH OCCURS {$C$L17}          ; [] |118| 
;** --------------------------------------------------------------------------*
$C$L15:    
	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 117,column 23,is_stmt,isa 0

           B       .S2     $C$L19            ; [B_Sb64P] |117| 
||         MVK     .L1     1,A24             ; [A_L64P] |117| 
||         SUB     .S1X    B5,1,A20          ; [A_S64P] |117| 

	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 233,column 9,is_stmt,isa 0
           CMPEQ   .L1     A24,0,A0          ; [A_L64P] |233| 

   [ A0]   ZERO    .S2     B1                ; [B_Sb64P] |233| 
|| [!A0]   CMPGT   .L2     B6,0,B1           ; [B_L64P] |233| 

   [!B1]   BNOP            $C$L26,2          ; [] |233| 
	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 117,column 39,is_stmt,isa 0
           ; BRANCH OCCURS {$C$L19}          ; [] |117| 
;** --------------------------------------------------------------------------*
$C$L16:    
	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 233,column 9,is_stmt,isa 0
           CMPEQ   .L1     A24,0,A0          ; [A_L64P] |233| 
;** --------------------------------------------------------------------------*
$C$L17:    

   [!A0]   CMPGT   .L2     B6,0,B1           ; [B_L64P] |233| 
|| [ A0]   ZERO    .S2     B1                ; [B_Sb64P] |233| 

;** --------------------------------------------------------------------------*
$C$L18:    
   [!B1]   BNOP            $C$L26,2          ; [] |233| 
;** --------------------------------------------------------------------------*
$C$L19:    
	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 140,column 1,is_stmt,isa 0

   [ B1]   CMPEQ   .L2     B26,0,B5          ; [B_L64P] 
|| [ B1]   ADD     .D2     B18,16,B7         ; [B_D64P] 
|| [ B1]   MV      .S2     B6,B16            ; [B_Sb64P] |140| 
|| [ B1]   MVK     .S1     41,A8             ; [A_S64P] 
|| [ B1]   MVK     .L1     -1,A5             ; [A_L64P] |143| 
|| [!B1]   MVK     .D1     1,A5              ; [A_D64P] |234| 

	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 143,column 17,is_stmt,isa 0

   [ B1]   XOR     .L2     1,B5,B29          ; [B_L64P] 
|| [ B1]   SUB     .D2     B7,16,B5          ; [B_D64P] |143| 
|| [ B1]   MVK     .S2     16,B6             ; [B_Sb64P] |143| 
|| [!B1]   SHL     .S1     A5,A21,A5         ; [A_S64P] |234| 

	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 144,column 9,is_stmt,isa 0
   [ B1]   LDW     .D2T2   *++B5(16),B7      ; [B_D64P] |144| 
	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 233,column 9,is_stmt,isa 0
           ; BRANCHCC OCCURS {$C$L26}        ; [] |233| 
;** --------------------------------------------------------------------------*
           NOP             4                 ; [A_L64P] 
;** --------------------------------------------------------------------------*
;**   BEGIN LOOP $C$L20
;** --------------------------------------------------------------------------*
$C$L20:    
	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 143,column 17,is_stmt,isa 0

           CMPEQ   .L2     B7,B16,B7         ; [B_L64P] |144| 
||         SUB     .S2     B6,1,B6           ; [B_Sb64P] |143| 
||         ADD     .L1     1,A5,A5           ; [A_L64P] |143| 

	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 144,column 9,is_stmt,isa 0
           SUB     .L2     B7,1,B1           ; [B_L64P] |144| 
	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 143,column 17,is_stmt,isa 0
           AND     .L2     B1,B6,B2          ; [B_L64P] |143| 

   [ B2]   BNOP            $C$L20,5          ; [] |143| 
|| [ B2]   LDW     .D2T2   *++B5(16),B7      ; [B_D64P] |144| 

           ; BRANCHCC OCCURS {$C$L20}        ; [] |143| 
;** --------------------------------------------------------------------------*
	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 141,column 24,is_stmt,isa 0

   [!B1]   MV      .L2X    A5,B5             ; [B_L64P] |141| 
|| [ B1]   MVK     .S2     16,B5             ; [B_Sb64P] |141| 
||         ZERO    .L1     A18               ; [A_L64P] |141| 

	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 146,column 5,is_stmt,isa 0
           MVK     .S2     16,B6             ; [B_Sb64P] |146| 

           CMPEQ   .L2     B5,B6,B1          ; [B_L64P] |146| 
||         MV      .S2     B18,B6            ; [B_Sb64P] |147| 

   [!B1]   BNOP            $C$L22,5          ; [] |146| 
|| [ B1]   LDW     .D2T2   *++B6(16),B30     ; [B_D64P] |148| 
|| [ B1]   MVK     .L1     -1,A5             ; [A_L64P] |147| 
|| [ B1]   MVK     .S2     16,B7             ; [B_Sb64P] |147| 

           ; BRANCHCC OCCURS {$C$L22}        ; [] |146| 
;** --------------------------------------------------------------------------*
;**   BEGIN LOOP $C$L21
;** --------------------------------------------------------------------------*
$C$L21:    
	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 147,column 21,is_stmt,isa 0

           CMPEQ   .L2     B30,0,B30         ; [B_L64P] |148| 
||         SUB     .S2     B7,1,B7           ; [B_Sb64P] |147| 
||         ADD     .L1     1,A5,A5           ; [A_L64P] |147| 

	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 148,column 13,is_stmt,isa 0
           SUB     .L2     B30,1,B1          ; [B_L64P] |148| 
	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 147,column 21,is_stmt,isa 0
           AND     .L2     B1,B7,B2          ; [B_L64P] |147| 

   [ B2]   BNOP            $C$L21,5          ; [] |147| 
|| [ B2]   LDW     .D2T2   *++B6(16),B30     ; [B_D64P] |148| 

           ; BRANCHCC OCCURS {$C$L21}        ; [] |147| 
;** --------------------------------------------------------------------------*
	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 148,column 40,is_stmt,isa 0
   [!B1]   MV      .L2X    A5,B5             ; [B_L64P] |148| 
;** --------------------------------------------------------------------------*
$C$L22:    
	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 151,column 5,is_stmt,isa 0
           MVK     .S2     16,B6             ; [B_Sb64P] |151| 
           CMPEQ   .L2     B5,B6,B1          ; [B_L64P] |151| 

   [ B1]   ADD     .D2     B18,24,B5         ; [B_D64P] 
|| [!B1]   B       .S1     $C$L24            ; [A_S64P] |151| 
|| [ B1]   MV      .L2X    A18,B6            ; [B_L64P] 

   [ B1]   MV      .L2X    A18,B7            ; [B_L64P] 
|| [ B1]   LDW     .D2T1   *B18(8),A7        ; [B_D64P] 

           MV      .L1X    B5,A6             ; [A_L64P] 
	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 155,column 13,is_stmt,isa 0
   [ B1]   LDW     .D1T1   *A6++(16),A5      ; [A_D64P] |155| 
	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 153,column 21,is_stmt,isa 0
   [ B1]   MVK     .S1     16,A0             ; [A_S64P] |153| 
   [ B1]   MV      .L2X    A18,B5            ; [B_L64P] 
	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 151,column 5,is_stmt,isa 0
           ; BRANCHCC OCCURS {$C$L24}        ; [] |151| 
;** --------------------------------------------------------------------------*
           NOP             2                 ; [A_L64P] 
;** --------------------------------------------------------------------------*
;**   BEGIN LOOP $C$L23
;** --------------------------------------------------------------------------*
$C$L23:    
	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 153,column 21,is_stmt,isa 0

           SUB     .L1     A0,1,A0           ; [A_L64P] |153| 
||         SUB     .S1     A7,A5,A5          ; [A_S64P] |155| 

   [ A0]   B       .S2     $C$L23            ; [B_Sb64P] |153| 
||         CMPGTU  .L1     A5,A18,A1         ; [A_L64P] |155| 

	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 155,column 13,is_stmt,isa 0

   [ A1]   MV      .L1     A5,A18            ; [A_L64P] |155| 
|| [ A0]   LDW     .D1T1   *A6++(16),A5      ; [A_D64P] |155| 
|| [ A1]   MV      .L2     B6,B5             ; [B_L64P] |155| 

	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 153,column 21,is_stmt,isa 0
           ADD     .L2     1,B6,B6           ; [B_L64P] |153| 
	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 157,column 9,is_stmt,isa 0
   [!A0]   SHL     .S2     B5,4,B6           ; [B_Sb64P] |157| 
   [!A0]   ADD     .L2     B18,B6,B6         ; [B_L64P] |157| 
   [!A0]   STW     .D2T2   B7,*B6(16)        ; [B_D64P] |157| 
	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 153,column 21,is_stmt,isa 0
           ; BRANCHCC OCCURS {$C$L23}        ; [] |153| 
;** --------------------------------------------------------------------------*
$C$L24:    
	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 160,column 5,is_stmt,isa 0
           SHL     .S1X    B5,4,A5           ; [A_S64P] |160| 
           ADD     .L1X    B18,A5,A5         ; [A_L64P] |160| 
           LDNDW   .D1T2   *A5(16),B7:B6     ; [A_D64P] |160| 
	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 159,column 5,is_stmt,isa 0
           SHL     .S2     B5,4,B5           ; [B_Sb64P] |159| 
           ADD     .L2     B18,B5,B5         ; [B_L64P] |159| 
	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 240,column 9,is_stmt,isa 0
           MPYLI   .M1     A25,A20,A7:A6     ; [A_M64P] |240| 
           MVKL    .S1     tpf_r1_thr_bits,A31 ; [A_S64P] |240| 
	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 160,column 5,is_stmt,isa 0
           CMPEQ   .L2     B7,B9,B7          ; [B_L64P] |160| 
           CMPEQ   .L2     B6,B16,B6         ; [B_L64P] |160| 
	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 159,column 5,is_stmt,isa 0

           AND     .L2     B7,B6,B1          ; [B_L64P] |160| 
||         ADD     .D2     B5,16,B7          ; [B_D64P] |159| 

	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 160,column 5,is_stmt,isa 0

   [!B1]   MVK     .L2     1,B6              ; [B_L64P] |163| 
|| [ B1]   LDW     .D2T2   *B18(8),B17       ; [B_D64P] |160| 

   [ B1]   LDW     .D2T1   *B5(24),A23       ; [B_D64P] |160| 
   [!B1]   ZERO    .L1     A0                ; [A_L64P] |160| 
	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 163,column 9,is_stmt,isa 0
   [!B1]   STW     .D2T2   B6,*B7(12)        ; [B_D64P] |163| 
	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 161,column 9,is_stmt,isa 0
   [!B1]   STW     .D2T2   B16,*B7(0)        ; [B_D64P] |161| 
	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 162,column 9,is_stmt,isa 0
   [!B1]   STW     .D2T2   B9,*B7(4)         ; [B_D64P] |162| 
	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 160,column 5,is_stmt,isa 0
   [ B1]   SUB     .L2X    B17,A23,B6        ; [B_L64P] |160| 
   [!B1]   LDW     .D2T2   *B18(8),B17       ; [B_D64P] 
   [ B1]   CMPGTU  .L1X    B6,3,A0           ; [A_L64P] |160| 
	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 161,column 9,is_stmt,isa 0

   [ A0]   MVK     .L2     1,B6              ; [B_L64P] |163| 
|| [ A0]   STW     .D2T2   B16,*B7(0)        ; [B_D64P] |161| 

	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 163,column 9,is_stmt,isa 0
   [ A0]   STW     .D2T2   B6,*B7(12)        ; [B_D64P] |163| 
	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 162,column 9,is_stmt,isa 0
   [ A0]   STW     .D2T2   B9,*B7(4)         ; [B_D64P] |162| 
   [ A0]   LDW     .D2T2   *B18(8),B17       ; [B_D64P] 
           MV      .L1     A0,A2             ; [A_L64P] 
   [!B1]   MVK     .L1     1,A2              ; [A_L64P] 
	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 240,column 9,is_stmt,isa 0
           MVKH    .S1     tpf_r1_thr_bits,A31 ; [A_S64P] |240| 
           CMPLT   .L1     A20,A8,A5         ; [A_L64P] |240| 
	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 164,column 12,is_stmt,isa 0
   [!A2]   CMPEQ   .L1X    A23,B17,A1        ; [A_L64P] |164| 
   [ A0]   MVK     .L1     1,A1              ; [A_L64P] |164| 
   [!B1]   MVK     .L1     1,A1              ; [A_L64P] |164| 
	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 165,column 34,is_stmt,isa 0
   [!A1]   ADD     .D2     B5,28,B6          ; [B_D64P] |165| 
   [!A1]   LDW     .D2T2   *B6(0),B5         ; [B_D64P] |165| 
   [!A1]   ADD     .L2     -1,B23,B16        ; [B_L64P] 
           NOP             3                 ; [A_L64P] 
   [!A1]   CMPLTU  .L2     B5,B16,B16        ; [B_L64P] |165| 
   [!A1]   ADD     .L2     B5,B16,B5         ; [B_L64P] |165| 

   [!A1]   STW     .D2T2   B5,*B6(0)         ; [B_D64P] |165| 
||         CMPEQ   .L2X    A24,1,B5          ; [B_L64P] |240| 

	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 240,column 9,is_stmt,isa 0

           AND     .L2X    B5,A5,B6          ; [B_L64P] |240| 
||         SHR     .S1     A6,14,A5          ; [A_S64P] |240| 
|| [!A1]   LDW     .D2T2   *B18(8),B17       ; [B_D64P] 

           AND     .L2     B29,B6,B1         ; [B_L64P] |240| 
||         ADDAW   .D1     A31,A5,A5         ; [A_D64P] |240| 

   [ B1]   LDW     .D1T1   *A5(-4),A5        ; [A_D64P] |240| 
	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 168,column 5,is_stmt,isa 0
           LDW     .D2T2   *B7(12),B6        ; [B_D64P] |168| 
	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 240,column 9,is_stmt,isa 0
   [!B1]   ZERO    .L1     A0                ; [A_L64P] |240| 
	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 167,column 5,is_stmt,isa 0
           STW     .D2T2   B17,*B7(8)        ; [B_D64P] |167| 
           NOP             1                 ; [A_L64P] 
	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 240,column 9,is_stmt,isa 0
   [ B1]   CMPGTU  .L1     A19,A5,A0         ; [A_L64P] |240| 
           MV      .L1     A0,A2             ; [A_L64P] guard predicate rewrite

           MV      .L2X    A0,B1             ; [B_L64P] |240| branch predicate copy
|| [ A0]   B       .S1     $C$L25            ; [A_S64P] |240| 
||         CMPGT   .L1X    A20,B21,A0        ; [A_L64P] |250| 

	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 250,column 13,is_stmt,isa 0

   [ A0]   ZERO    .S2     B7                ; [B_Sb64P] |250| 
|| [!A0]   CMPGT   .L2     B21,0,B7          ; [B_L64P] |250| 
|| [!A2]   CMPEQ   .L1     A24,4,A5          ; [A_L64P] |250| 

           AND     .L2     B5,B7,B7          ; [B_L64P] |250| 
|| [!A2]   AND     .S2     1,B5,B5           ; [B_Sb64P] |260| 

	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 260,column 9,is_stmt,isa 0
   [!A2]   CMPEQ   .L2     B5,0,B29          ; [B_L64P] |260| 
	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 242,column 13,is_stmt,isa 0

           OR      .L1X    B7,A5,A0          ; [A_L64P] |250| 
|| [ B1]   LDW     .D1T1   *A4(16),A5        ; [A_D64P] |242| 

	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 244,column 13,is_stmt,isa 0

   [ B1]   B       .S2     $C$L28            ; [B_Sb64P] |244| 
|| [!A0]   MVK     .L2     3,B5              ; [B_L64P] |250| 
|| [ A0]   MVK     .D2     2,B5              ; [B_D64P] |250| 

	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 240,column 9,is_stmt,isa 0
           ; BRANCHCC OCCURS {$C$L25}        ; [] |240| 
;** --------------------------------------------------------------------------*
	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 253,column 9,is_stmt,isa 0

           CMPLTU  .L2     B6,B5,B1          ; [B_L64P] |253| 
||         MVKL    .S2     0x186a0,B16       ; [B_Sb64P] |260| 
||         CMPEQ   .L1     A17,0,A6          ; [A_L64P] |260| 
||         MVK     .D2     1,B30             ; [B_D64P] |259| 

	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 254,column 13,is_stmt,isa 0

   [ B1]   LDW     .D1T1   *A4(20),A5        ; [A_D64P] |254| 
||         MVKH    .S2     0x186a0,B16       ; [B_Sb64P] |260| 
||         CMPLT   .L1     A20,A17,A7        ; [A_L64P] |260| 
|| [ B1]   ZERO    .S1     A0                ; [A_S64P] |263| 

	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 259,column 9,is_stmt,isa 0

   [!B1]   B       .S2     $C$L27            ; [B_Sb64P] |263| 
||         CMPEQ   .L2     B28,B16,B31       ; [B_L64P] |260| 
||         OR      .D1     A6,A7,A8          ; [A_D64P] 
||         SHL     .S1X    B30,A21,A7        ; [A_S64P] |259| 
||         CMPEQ   .L1     A24,3,A30         ; [A_L64P] |263| 

	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 256,column 13,is_stmt,isa 0

   [ B1]   B       .S2     $C$L27            ; [B_Sb64P] |256| 
||         OR      .L2     B29,B31,B2        ; [B_L64P] |260| 
||         XOR     .S1     1,A8,A29          ; [A_S64P] 
||         CMPEQ   .L1     A24,2,A31         ; [A_L64P] |263| 
|| [ B1]   MV      .D1X    B30,A1            ; [A_D64P] |259| 

	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 255,column 13,is_stmt,isa 0

   [!B1]   OR      .L1     A30,A31,A0        ; [A_L64P] |263| 
|| [!B1]   OR      .L2X    A7,B24,B24        ; [B_L64P] |259| 
|| [ B1]   STW     .D1T2   B9,*A4(48)        ; [A_D64P] |255| 

	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 260,column 9,is_stmt,isa 0
   [!B1]   OR      .L1X    A29,B2,A1         ; [A_L64P] |260| 
	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 225,column 17,is_stmt,isa 0

   [!B1]   SUB     .L1     A22,1,A0          ; [A_L64P] |225| 
||         ADD     .S1     1,A5,A5           ; [A_S64P] |254| 
|| [ A0]   MV      .D1X    B30,A3            ; [A_D64P] |263| 

	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 254,column 13,is_stmt,isa 0

   [ B1]   STW     .D1T1   A5,*A4(20)        ; [A_D64P] |254| 
|| [!A1]   MV      .L1     A20,A17           ; [A_L64P] |261| 

	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 263,column 65,is_stmt,isa 0
           ; BRANCHCC OCCURS {$C$L27}        ; [] |263| 
;** --------------------------------------------------------------------------*
	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 225,column 17,is_stmt,isa 0
           SUB     .L1     A22,1,A0          ; [A_L64P] |225| 
	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 256,column 13,is_stmt,isa 0
           ; BRANCH OCCURS {$C$L27}          ; [] |256| 
;** --------------------------------------------------------------------------*
$C$L25:    
	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 225,column 17,is_stmt,isa 0

           SUB     .L1     A22,1,A0          ; [A_L64P] |225| 
||         SUB     .S1     A22,1,A22         ; [A_S64P] |225| 
||         ADD     .D1     1,A21,A21         ; [A_D64P] |225| 
||         ADDK    .S2     108,B20           ; [B_Sb64P] |225| 

   [ A0]   BNOP            $C$L9,1           ; [] |225| 
||         STW     .D1T2   B9,*A4(48)        ; [A_D64P] |243| 

	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 242,column 13,is_stmt,isa 0
           ADD     .L1     1,A5,A5           ; [A_L64P] |242| 
           STW     .D1T1   A5,*A4(16)        ; [A_D64P] |242| 
	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 244,column 13,is_stmt,isa 0
           ; BRANCH OCCURS {$C$L28}          ; [] |244| 
;** --------------------------------------------------------------------------*
$C$L26:    
	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 225,column 17,is_stmt,isa 0

           SUB     .L1     A22,1,A0          ; [A_L64P] |225| 
||         OR      .L2X    A5,B24,B24        ; [B_L64P] |234| 

;** --------------------------------------------------------------------------*
$C$L27:    

   [ A0]   BNOP            $C$L9,3           ; [] |225| 
||         SUB     .L1     A22,1,A22         ; [A_L64P] |225| 
||         ADD     .D1     1,A21,A21         ; [A_D64P] |225| 
||         ADDK    .S2     108,B20           ; [B_Sb64P] |225| 

;** --------------------------------------------------------------------------*
$C$L28:    
	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 112,column 5,is_stmt,isa 0

   [ A0]   LDW     .D2T2   *B20(36),B9       ; [B_D64P] |228| 
|| [ A0]   ZERO    .L1     A20               ; [A_L64P] |112| 

	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 227,column 9,is_stmt,isa 0
   [ A0]   LDNDW   .D2T2   *B20(4),B7:B6     ; [B_D64P] |227| 
	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 225,column 17,is_stmt,isa 0
           ; BRANCHCC OCCURS {$C$L9}         ; [] |225| 
;** --------------------------------------------------------------------------*
$C$L29:    
	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 268,column 10,is_stmt,isa 0

   [!B0]   BNOP            $C$L32,3          ; [] |268| 
|| [ B0]   MVK     .L2     1,B5              ; [B_L64P] |269| 
||         ZERO    .D2     B6                ; [B_D64P] |268| 
||         MV      .L1X    B0,A0             ; [A_L64P] 
||         ZERO    .S1     A21               ; [A_S64P] |268| 

	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 269,column 9,is_stmt,isa 0
   [ B0]   SHL     .S2     B5,B6,B5          ; [B_Sb64P] |269| 
   [ B0]   AND     .L2     B24,B5,B1         ; [B_L64P] |269| 
	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 268,column 17,is_stmt,isa 0
           ; BRANCHCC OCCURS {$C$L32}        ; [] |268| 
;** --------------------------------------------------------------------------*
	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 269,column 9,is_stmt,isa 0

           MV      .S2     B1,B2             ; [B_Sb64P] guard predicate rewrite
||         MV      .L1X    B1,A1             ; [A_L64P] |269| branch predicate copy
|| [!B1]   B       .S1     $C$L31            ; [A_S64P] |269| 
|| [ B1]   CMPEQ   .L2X    A21,B6,B1         ; [B_L64P] |270| 

	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 268,column 17,is_stmt,isa 0

   [!A1]   SUB     .L1     A0,1,A0           ; [A_L64P] |268| 
|| [!B2]   ZERO    .L2     B1                ; [B_L64P] |270| nullify predicate

;** --------------------------------------------------------------------------*
;**   BEGIN LOOP $C$L30
;** --------------------------------------------------------------------------*
$C$L30:    
	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 270,column 13,is_stmt,isa 0
   [ B1]   BNOP            $C$L31,3          ; [] |270| 
	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 269,column 9,is_stmt,isa 0
           ; BRANCHCC OCCURS {$C$L31}        ; [] |269| 
;** --------------------------------------------------------------------------*
	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 268,column 17,is_stmt,isa 0

   [!B1]   MVK     .S2     27,B5             ; [B_Sb64P] |272| 
|| [ B1]   SUB     .L1     A0,1,A0           ; [A_L64P] |268| 
|| [ B1]   ADD     .S1     1,A21,A21         ; [A_S64P] |274| 

	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 272,column 21,is_stmt,isa 0
   [!B1]   MPY32   .M2     B5,B6,B7          ; [B_M64P] |272| 
	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 270,column 13,is_stmt,isa 0
           ; BRANCHCC OCCURS {$C$L31}        ; [] |270| 
;** --------------------------------------------------------------------------*
	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 272,column 21,is_stmt,isa 0
           MVK     .S1     27,A5             ; [A_S64P] |272| 
           MPY32   .M1     A5,A21,A5         ; [A_M64P] |272| 
	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 268,column 17,is_stmt,isa 0
           SUB     .L1     A0,1,A0           ; [A_L64P] |268| 
	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 272,column 21,is_stmt,isa 0
           ADD     .L2     1,B7,B5           ; [B_L64P] |272| 
           LDW     .D2T2   *+B8[B5],B5       ; [B_D64P] |272| 
           ADD     .L2     2,B7,B31          ; [B_L64P] |272| 
           ADD     .L1     1,A5,A6           ; [A_L64P] |272| 
           ADD     .L2     3,B7,B30          ; [B_L64P] |272| 
           ADD     .L1     2,A5,A31          ; [A_L64P] |272| 
           STW     .D1T2   B5,*+A9[A6]       ; [A_D64P] |272| 
           LDW     .D2T2   *+B8[B31],B5      ; [B_D64P] |272| 
           ADD     .L2     4,B7,B29          ; [B_L64P] |272| 
           ADD     .L1     3,A5,A30          ; [A_L64P] |272| 
           ADD     .L2     5,B7,B28          ; [B_L64P] |272| 
           ADD     .L1     4,A5,A7           ; [A_L64P] |272| 
           STW     .D1T2   B5,*+A9[A31]      ; [A_D64P] |272| 
           LDW     .D2T2   *+B8[B30],B5      ; [B_D64P] |272| 
           ADD     .L2     6,B7,B27          ; [B_L64P] |272| 
           ADD     .L1     5,A5,A29          ; [A_L64P] |272| 
           ADD     .L2     7,B7,B26          ; [B_L64P] |272| 
           ADD     .L1     6,A5,A28          ; [A_L64P] |272| 
           STW     .D1T2   B5,*+A9[A30]      ; [A_D64P] |272| 
           LDW     .D2T1   *+B8[B29],A6      ; [B_D64P] |272| 
           ADD     .L2     8,B7,B25          ; [B_L64P] |272| 
           ADD     .L1     7,A5,A27          ; [A_L64P] |272| 
           ADD     .L2     9,B7,B23          ; [B_L64P] |272| 
           ADD     .L1     8,A5,A26          ; [A_L64P] |272| 
           STW     .D1T1   A6,*+A9[A7]       ; [A_D64P] |272| 
           LDW     .D2T2   *+B8[B28],B5      ; [B_D64P] |272| 
           ADD     .L2     10,B7,B22         ; [B_L64P] |272| 
           ADD     .L1     9,A5,A25          ; [A_L64P] |272| 
           ADD     .L2     11,B7,B21         ; [B_L64P] |272| 
           ADD     .L1     10,A5,A24         ; [A_L64P] |272| 
           STW     .D1T2   B5,*+A9[A29]      ; [A_D64P] |272| 
           LDW     .D2T1   *+B8[B27],A6      ; [B_D64P] |272| 
           ADD     .L2     12,B7,B20         ; [B_L64P] |272| 
           ADD     .L1     11,A5,A23         ; [A_L64P] |272| 
           ADD     .L2     13,B7,B17         ; [B_L64P] |272| 
           ADD     .L1     12,A5,A22         ; [A_L64P] |272| 
           STW     .D1T1   A6,*+A9[A28]      ; [A_D64P] |272| 
           LDW     .D2T1   *+B8[B26],A6      ; [B_D64P] |272| 
           ADD     .L2     14,B7,B16         ; [B_L64P] |272| 
           ADD     .L1     13,A5,A20         ; [A_L64P] |272| 
           ADD     .L2     15,B7,B9          ; [B_L64P] |272| 
           ADD     .L1     14,A5,A19         ; [A_L64P] |272| 
           STW     .D1T1   A6,*+A9[A27]      ; [A_D64P] |272| 
           LDW     .D2T1   *+B8[B25],A6      ; [B_D64P] |272| 
           ADD     .D2     B7,16,B2          ; [B_D64P] |272| 
           ADD     .L1     15,A5,A18         ; [A_L64P] |272| 
           ADD     .D2     B7,17,B1          ; [B_D64P] |272| 
           ADD     .D1     A5,16,A8          ; [A_D64P] |272| 
           STW     .D1T1   A6,*+A9[A26]      ; [A_D64P] |272| 
           LDW     .D2T1   *+B8[B23],A6      ; [B_D64P] |272| 
           ADD     .D2     B7,18,B31         ; [B_D64P] |272| 
           ADD     .D1     A5,17,A2          ; [A_D64P] |272| 
           ADD     .D1     A5,18,A1          ; [A_D64P] |272| 
           ADD     .D2     B7,19,B30         ; [B_D64P] |272| 
           STW     .D1T1   A6,*+A9[A25]      ; [A_D64P] |272| 
           LDW     .D2T1   *+B8[B22],A6      ; [B_D64P] |272| 
           ADD     .D1     A5,19,A31         ; [A_D64P] |272| 
           ADD     .D2     B7,20,B29         ; [B_D64P] |272| 
           ADD     .D1     A5,20,A30         ; [A_D64P] |272| 
           ADD     .D2     B7,21,B28         ; [B_D64P] |272| 
           STW     .D1T1   A6,*+A9[A24]      ; [A_D64P] |272| 
           LDW     .D2T2   *+B8[B21],B5      ; [B_D64P] |272| 
           ADD     .D1     A5,21,A7          ; [A_D64P] |272| 
           ADD     .D2     B7,22,B27         ; [B_D64P] |272| 
           ADD     .D1     A5,22,A29         ; [A_D64P] |272| 
           ADD     .D2     B7,23,B26         ; [B_D64P] |272| 
           STW     .D1T2   B5,*+A9[A23]      ; [A_D64P] |272| 
           LDW     .D2T2   *+B8[B20],B5      ; [B_D64P] |272| 
           ADD     .D1     A5,23,A28         ; [A_D64P] |272| 
           ADD     .D2     B7,24,B25         ; [B_D64P] |272| 
           ADD     .D1     A5,24,A27         ; [A_D64P] |272| 
           ADD     .D2     B7,25,B23         ; [B_D64P] |272| 
           STW     .D1T2   B5,*+A9[A22]      ; [A_D64P] |272| 
           LDW     .D2T2   *+B8[B17],B5      ; [B_D64P] |272| 
           ADD     .D1     A5,25,A26         ; [A_D64P] |272| 
           ADD     .D2     B7,26,B22         ; [B_D64P] |272| 
           ADD     .D1     A5,26,A25         ; [A_D64P] |272| 
           ADD     .D2     B7,27,B21         ; [B_D64P] |272| 
           STW     .D1T2   B5,*+A9[A20]      ; [A_D64P] |272| 
           LDW     .D2T2   *+B8[B16],B5      ; [B_D64P] |272| 
	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 274,column 13,is_stmt,isa 0
           ADD     .L1     1,A21,A21         ; [A_L64P] |274| 
	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 272,column 21,is_stmt,isa 0
           ADD     .D1     A5,27,A24         ; [A_D64P] |272| 
           NOP             2                 ; [A_L64P] 
           STW     .D1T2   B5,*+A9[A19]      ; [A_D64P] |272| 
           LDW     .D2T2   *+B8[B9],B5       ; [B_D64P] |272| 
           NOP             4                 ; [A_L64P] 
           STW     .D1T2   B5,*+A9[A18]      ; [A_D64P] |272| 
           LDW     .D2T1   *+B8[B2],A6       ; [B_D64P] |272| 
           NOP             4                 ; [A_L64P] 
           STW     .D1T1   A6,*+A9[A8]       ; [A_D64P] |272| 
           LDW     .D2T1   *+B8[B1],A6       ; [B_D64P] |272| 
           NOP             4                 ; [A_L64P] 
           STW     .D1T1   A6,*+A9[A2]       ; [A_D64P] |272| 
           LDW     .D2T1   *+B8[B31],A6      ; [B_D64P] |272| 
           NOP             4                 ; [A_L64P] 
           STW     .D1T1   A6,*+A9[A1]       ; [A_D64P] |272| 
           LDW     .D2T2   *+B8[B30],B5      ; [B_D64P] |272| 
           NOP             4                 ; [A_L64P] 
           STW     .D1T2   B5,*+A9[A31]      ; [A_D64P] |272| 
           LDW     .D2T2   *+B8[B29],B5      ; [B_D64P] |272| 
           NOP             4                 ; [A_L64P] 
           STW     .D1T2   B5,*+A9[A30]      ; [A_D64P] |272| 
           LDW     .D2T2   *+B8[B28],B5      ; [B_D64P] |272| 
           NOP             4                 ; [A_L64P] 
           STW     .D1T2   B5,*+A9[A7]       ; [A_D64P] |272| 
           LDW     .D2T1   *+B8[B27],A6      ; [B_D64P] |272| 
           NOP             4                 ; [A_L64P] 
           STW     .D1T1   A6,*+A9[A29]      ; [A_D64P] |272| 
           LDW     .D2T1   *+B8[B26],A6      ; [B_D64P] |272| 
           NOP             4                 ; [A_L64P] 
           STW     .D1T1   A6,*+A9[A28]      ; [A_D64P] |272| 
           LDW     .D2T1   *+B8[B25],A6      ; [B_D64P] |272| 
           NOP             4                 ; [A_L64P] 
           STW     .D1T1   A6,*+A9[A27]      ; [A_D64P] |272| 
           LDW     .D2T2   *+B8[B23],B5      ; [B_D64P] |272| 
           NOP             4                 ; [A_L64P] 
           STW     .D1T2   B5,*+A9[A26]      ; [A_D64P] |272| 
           LDW     .D2T2   *+B8[B22],B5      ; [B_D64P] |272| 
           NOP             4                 ; [A_L64P] 
           STW     .D1T2   B5,*+A9[A25]      ; [A_D64P] |272| 
           LDW     .D2T2   *+B8[B21],B5      ; [B_D64P] |272| 
           NOP             4                 ; [A_L64P] 
           STW     .D1T2   B5,*+A9[A24]      ; [A_D64P] |272| 
;** --------------------------------------------------------------------------*
$C$L31:    
	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 268,column 17,is_stmt,isa 0

   [ A0]   MVK     .L2     1,B5              ; [B_L64P] |269| 
|| [ A0]   B       .S1     $C$L30            ; [A_S64P] |268| 
||         ADD     .S2     1,B6,B6           ; [B_Sb64P] |268| 

	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 269,column 9,is_stmt,isa 0
   [ A0]   SHL     .S2     B5,B6,B5          ; [B_Sb64P] |269| 
   [ A0]   AND     .L2     B24,B5,B1         ; [B_L64P] |269| 

   [!A0]   MVK     .L2     1,B1              ; [B_L64P] |269| nullify predicate
|| [ A0]   MV      .S2     B1,B2             ; [B_Sb64P] guard predicate rewrite

   [!B1]   B       .S1     $C$L31            ; [A_S64P] |269| 
|| [ A0]   MV      .L1X    B1,A1             ; [A_L64P] |269| branch predicate copy
|| [ B1]   CMPEQ   .L2X    A21,B6,B1         ; [B_L64P] |270| 

	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 268,column 17,is_stmt,isa 0

   [!B2]   ZERO    .L2     B1                ; [B_L64P] |270| nullify predicate
|| [!A1]   SUB     .L1     A0,1,A0           ; [A_L64P] |268| 

           ; BRANCHCC OCCURS {$C$L30}        ; [] |268| 
;** --------------------------------------------------------------------------*
$C$L32:    
           MVK     .S1     27,A5             ; [A_S64P] 
           MPY32   .M1     A5,A21,A5         ; [A_M64P] 
	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 277,column 17,is_stmt,isa 0
           CMPLTU  .L2X    A21,B0,B1         ; [B_L64P] |277| 
           ZERO    .L2     B16               ; [B_L64P] 
           ZERO    .L2     B17               ; [B_L64P] 
           ADD     .D1     A5,25,A19         ; [A_D64P] 

           ADD     .L1     1,A5,A6           ; [A_L64P] 
||         ADD     .D1     A5,21,A8          ; [A_D64P] 

           ADDAW   .D1     A9,A6,A7          ; [A_D64P] 
           ADD     .D1     A5,23,A18         ; [A_D64P] 
           ADD     .D1     A5,27,A20         ; [A_D64P] 
           ADD     .D1     A5,17,A26         ; [A_D64P] 
           ADD     .D1     A5,19,A25         ; [A_D64P] 

           ADDAW   .D1     A9,A19,A19        ; [A_D64P] 
||         ADD     .L1     3,A5,A31          ; [A_L64P] 

           ADD     .L1     7,A5,A29          ; [A_L64P] 
||         ADDAW   .D1     A9,A31,A22        ; [A_D64P] 

           ADD     .L1     11,A5,A27         ; [A_L64P] 
||         ADDAW   .D1     A9,A29,A23        ; [A_D64P] 

           ADD     .L1     13,A5,A2          ; [A_L64P] 
||         ADDAW   .D1     A9,A27,A24        ; [A_D64P] 

           ADDAW   .D1     A9,A2,A6          ; [A_D64P] 
           ADDAW   .D1     A9,A8,A8          ; [A_D64P] 

           ADD     .L1     5,A5,A30          ; [A_L64P] 
||         ADDAW   .D1     A9,A18,A18        ; [A_D64P] 

   [!B1]   B       .S2     $C$L34            ; [B_Sb64P] |277| 
||         MV      .L2X    A7,B5             ; [B_L64P] 
||         ADDAW   .D1     A9,A30,A7         ; [A_D64P] 

           MV      .L2X    A19,B9            ; [B_L64P] 
||         ADDAW   .D1     A9,A20,A19        ; [A_D64P] 

           ADD     .L1     9,A5,A28          ; [A_L64P] 
||         MV      .L2X    A6,B8             ; [B_L64P] 
||         ADDAW   .D1     A9,A26,A6         ; [A_D64P] 

           MV      .L2X    A7,B6             ; [B_L64P] 
||         ADDAW   .D1     A9,A28,A7         ; [A_D64P] 
||         ADD     .L1     15,A5,A1          ; [A_L64P] 

           ADDAW   .D1     A9,A1,A5          ; [A_D64P] 
	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 278,column 14,is_stmt,isa 0

           SUB     .L1X    B0,A21,A0         ; [A_L64P] |278| 
||         MV      .L2X    A7,B7             ; [B_L64P] 
||         ADDAW   .D1     A9,A25,A7         ; [A_D64P] 
||         ZERO    .S1     A20               ; [A_S64P] 

	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 277,column 17,is_stmt,isa 0
           ; BRANCHCC OCCURS {$C$L34}        ; [] |277| 
;** --------------------------------------------------------------------------*
;**   BEGIN LOOP $C$L33
;** --------------------------------------------------------------------------*
$C$L33:    
; Peeled loop iterations for unrolled loop:

           SUB     .L1     A0,1,A0           ; [A_L64P] |277| 
||         MV      .L2X    A8,B29            ; [B_L64P] |277| 
||         MV      .S2     B6,B20            ; [B_Sb64P] |277| 
||         STNDW   .D2T2   B17:B16,*B6(0)    ; [B_D64P] |279| 

           MV      .L2X    A6,B30            ; [B_L64P] |277| 
||         ADDK    .S2     108,B29           ; [B_Sb64P] |277| 
||         STNDW   .D1T2   B17:B16,*A24(0)   ; [A_D64P] |279| 

           ADDK    .S2     108,B30           ; [B_Sb64P] |277| 
||         MV      .L2X    A6,B6             ; [B_L64P] |277| 
||         STNDW   .D2T2   B17:B16,*B9(0)    ; [B_D64P] |279| 
||         ADDK    .S1     108,A24           ; [A_S64P] |277| 

           ADDK    .S2     108,B20           ; [B_Sb64P] |277| 
||         MV      .L2X    A8,B31            ; [B_L64P] |277| 
||         MV      .L1X    B29,A8            ; [A_L64P] |277| 
||         STNDW   .D2T2   B17:B16,*B6(0)    ; [B_D64P] |279| 

           MV      .L1X    B30,A6            ; [A_L64P] |277| 
||         MV      .L2     B20,B6            ; [B_L64P] |277| 
||         STNDW   .D2T2   B17:B16,*B31(0)   ; [B_D64P] |279| 
||         ADDK    .S2     108,B9            ; [B_Sb64P] |277| 

           STNDW   .D2T2   B17:B16,*B8(0)    ; [B_D64P] |279| 
||         ADDK    .S2     108,B8            ; [B_Sb64P] |277| 

           STNDW   .D1T2   B17:B16,*A18(0)   ; [A_D64P] |279| 
||         ADDK    .S1     108,A18           ; [A_S64P] |277| 

           STNDW   .D1T2   B17:B16,*A23(0)   ; [A_D64P] |279| 
||         ADDK    .S1     108,A23           ; [A_S64P] |277| 

           STNDW   .D1T2   B17:B16,*A22(0)   ; [A_D64P] |279| 
||         ADDK    .S1     108,A22           ; [A_S64P] |277| 

   [ A0]   B       .S1     $C$L33            ; [A_S64P] |277| 
||         STNDW   .D2T2   B17:B16,*B7(0)    ; [B_D64P] |279| 
||         ADDK    .S2     108,B7            ; [B_Sb64P] |277| 

           STNDW   .D2T2   B17:B16,*B5(0)    ; [B_D64P] |279| 
||         ADDK    .S2     108,B5            ; [B_Sb64P] |277| 

           STNDW   .D1T2   B17:B16,*A7(0)    ; [A_D64P] |279| 
||         ADDK    .S1     108,A7            ; [A_S64P] |277| 

	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 279,column 13,is_stmt,isa 0
           STNDW   .D1T2   B17:B16,*A5(0)    ; [A_D64P] |279| 
	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 277,column 17,is_stmt,isa 0
           ADDK    .S1     108,A5            ; [A_S64P] |277| 
	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 279,column 13,is_stmt,isa 0
           STW     .D1T1   A20,*A19++(108)   ; [A_D64P] |279| 
	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 277,column 17,is_stmt,isa 0
           ; BRANCHCC OCCURS {$C$L33}        ; [] |277| 
;** --------------------------------------------------------------------------*
$C$L34:    
	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 280,column 5,is_stmt,isa 0

           MV      .L1     A17,A0            ; [A_L64P] |280| 
||         STW     .D1T1   A21,*A9(0)        ; [A_D64P] |280| 

   [ A0]   MV      .L1     A17,A3            ; [A_L64P] |280| 
|| [!A0]   MV      .S1     A20,A5            ; [A_S64P] |282| 

	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 282,column 23,is_stmt,isa 0

   [ A0]   STW     .D2T1   A3,*B18(12)       ; [B_D64P] |282| 
|| [ A0]   MV      .L1     A20,A3            ; [A_L64P] |282| 

           MV      .L1     A3,A0             ; [A_L64P] |282| 
	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 283,column 21,is_stmt,isa 0

           MV      .L1X    B4,A0             ; [A_L64P] |42| 
|| [ A0]   STW     .D2T1   A5,*B18(12)       ; [B_D64P] |283| 

	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 289,column 5,is_stmt,isa 0
           LDW     .D1T1   *A4(52),A3        ; [A_D64P] |289| 
	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 286,column 5,is_stmt,isa 0
           LDW     .D1T1   *A4(12),A5        ; [A_D64P] |286| 
	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 285,column 5,is_stmt,isa 0
           LDW     .D1T2   *A4(8),B5         ; [A_D64P] |285| 
	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 287,column 5,is_stmt,isa 0
           STW     .D1T2   B0,*A4(40)        ; [A_D64P] |287| 
	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 288,column 5,is_stmt,isa 0
           STW     .D1T1   A21,*A4(44)       ; [A_D64P] |288| 
	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 289,column 5,is_stmt,isa 0
           ADD     .L1X    B19,A3,A3         ; [A_L64P] |289| 
	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 286,column 5,is_stmt,isa 0

           ADD     .L1     A21,A5,A5         ; [A_L64P] |286| 
||         STW     .D1T1   A3,*A4(52)        ; [A_D64P] |289| 
||         MVKL    .S1     0x8121ba10,A3     ; [A_S64P] |43| 

	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 285,column 5,is_stmt,isa 0

           ADD     .L2     B0,B5,B5          ; [B_L64P] |285| 
||         STW     .D1T1   A5,*A4(12)        ; [A_D64P] |286| 
||         MVKH    .S1     0x8121ba10,A3     ; [A_S64P] |43| 

           STW     .D1T2   B5,*A4(8)         ; [A_D64P] |285| 
	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 290,column 5,is_stmt,isa 0

           BNOP            $C$L36,4          ; [] |291| 
||         LDW     .D2T2   *B18(12),B5       ; [B_D64P] |290| 

           STW     .D1T2   B5,*A4(28)        ; [A_D64P] |290| 
||         ZERO    .L2     B5                ; [B_L64P] |42| 

	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 291,column 5,is_stmt,isa 0
           ; BRANCH OCCURS {$C$L36}          ; [] |291| 
;** --------------------------------------------------------------------------*
$C$L35:    
	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 214,column 9,is_stmt,isa 0

           STW     .D1T1   A3,*A4(24)        ; [A_D64P] |214| 
||         MVKL    .S1     0x8121ba10,A3     ; [A_S64P] |43| 
||         MV      .L1X    B4,A0             ; [A_L64P] |42| 
||         ZERO    .L2     B5                ; [B_L64P] |42| 

	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 216,column 9,is_stmt,isa 0

           MVKH    .S1     0x8121ba10,A3     ; [A_S64P] |43| 
||         STW     .D1T2   B0,*A4(44)        ; [A_D64P] |216| 

	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h",line 215,column 9,is_stmt,isa 0
           STW     .D1T2   B0,*A4(40)        ; [A_D64P] |215| 
;** --------------------------------------------------------------------------*
$C$L36:    
	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_dsp.c",line 42,column 5,is_stmt,isa 0
$C$DW$43	.dwtag  DW_TAG_TI_branch
	.dwattr $C$DW$43, DW_AT_low_pc(0x04)
	.dwattr $C$DW$43, DW_AT_TI_call
	.dwattr $C$DW$43, DW_AT_TI_return


   [ A0]   LDW     .D2T2   *B4(0),B5         ; [B_D64P] |42| 
||         CALLRET .S2     A3                ; [B_Sb64P] |43| 

	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_dsp.c",line 43,column 5,is_stmt,isa 0
           MVK     .S2     64,B4             ; [B_Sb64P] |43| 
           MV      .L1     A16,A4            ; [A_L64P] |43| 
           MVK     .L1     1,A6              ; [A_L64P] |43| 
           NOP             1                 ; [A_L64P] 
	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_dsp.c",line 42,column 5,is_stmt,isa 0
           STW     .D1T2   B5,*A16(60)       ; [A_D64P] |42| 
	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_dsp.c",line 43,column 5,is_stmt,isa 0
$C$RL0:    ; CALL-RETURN OCCURS  0           ; [] |43| 
	.dwattr $C$DW$2, DW_AT_TI_end_file("D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_dsp.c")
	.dwattr $C$DW$2, DW_AT_TI_end_line(0x2c)
	.dwattr $C$DW$2, DW_AT_TI_end_column(0x01)
	.dwendentry
	.dwendtag $C$DW$2

	.sect	".tpf_entry"
	.clink
	.global	tpf_publish_hook

$C$DW$44	.dwtag  DW_TAG_subprogram
	.dwattr $C$DW$44, DW_AT_name("tpf_publish_hook")
	.dwattr $C$DW$44, DW_AT_low_pc(tpf_publish_hook)
	.dwattr $C$DW$44, DW_AT_high_pc(0x00)
	.dwattr $C$DW$44, DW_AT_TI_symbol_name("tpf_publish_hook")
	.dwattr $C$DW$44, DW_AT_external
	.dwattr $C$DW$44, DW_AT_TI_begin_file("D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_dsp.c")
	.dwattr $C$DW$44, DW_AT_TI_begin_line(0x2f)
	.dwattr $C$DW$44, DW_AT_TI_begin_column(0x06)
	.dwattr $C$DW$44, DW_AT_decl_file("D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_dsp.c")
	.dwattr $C$DW$44, DW_AT_decl_line(0x2f)
	.dwattr $C$DW$44, DW_AT_decl_column(0x06)
	.dwattr $C$DW$44, DW_AT_TI_max_frame_size(0x18)
	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_dsp.c",line 48,column 1,is_stmt,address tpf_publish_hook,isa 0

	.dwfde $C$DW$CIE, tpf_publish_hook
$C$DW$45	.dwtag  DW_TAG_formal_parameter
	.dwattr $C$DW$45, DW_AT_name("tbl")
	.dwattr $C$DW$45, DW_AT_TI_symbol_name("tbl")
	.dwattr $C$DW$45, DW_AT_type(*$C$DW$T$52)
	.dwattr $C$DW$45, DW_AT_location[DW_OP_reg4]

$C$DW$46	.dwtag  DW_TAG_formal_parameter
	.dwattr $C$DW$46, DW_AT_name("ts")
	.dwattr $C$DW$46, DW_AT_TI_symbol_name("ts")
	.dwattr $C$DW$46, DW_AT_type(*$C$DW$T$52)
	.dwattr $C$DW$46, DW_AT_location[DW_OP_reg20]

$C$DW$47	.dwtag  DW_TAG_formal_parameter
	.dwattr $C$DW$47, DW_AT_name("aux")
	.dwattr $C$DW$47, DW_AT_TI_symbol_name("aux")
	.dwattr $C$DW$47, DW_AT_type(*$C$DW$T$3)
	.dwattr $C$DW$47, DW_AT_location[DW_OP_reg6]


;******************************************************************************
;* FUNCTION NAME: tpf_publish_hook                                            *
;*                                                                            *
;*   Regs Modified     : A0,A1,A2,A3,A4,A5,A6,A7,A8,A9,A10,A11,A16,A17,A18,   *
;*                           A19,A20,A21,A22,A23,A24,A25,A26,A27,A28,A29,A30, *
;*                           A31,B0,B1,B2,B3,B4,B5,B6,B7,B8,B9,B10,SP,B16,B17,*
;*                           B18,B19,B20,B21,B22,B23,B24,B25,B26,B27,B28,B29, *
;*                           B30,B31                                          *
;*   Regs Used         : A0,A1,A2,A3,A4,A5,A6,A7,A8,A9,A10,A11,A16,A17,A18,   *
;*                           A19,A20,A21,A22,A23,A24,A25,A26,A27,A28,A29,A30, *
;*                           A31,B0,B1,B2,B3,B4,B5,B6,B7,B8,B9,B10,DP,SP,B16, *
;*                           B17,B18,B19,B20,B21,B22,B23,B24,B25,B26,B27,B28, *
;*                           B29,B30,B31                                      *
;*   Local Frame Size  : 0 Args + 0 Auto + 24 Save = 24 byte                  *
;******************************************************************************
tpf_publish_hook:
;** --------------------------------------------------------------------------*
$C$DW$48	.dwtag  DW_TAG_variable
	.dwattr $C$DW$48, DW_AT_name("aux")
	.dwattr $C$DW$48, DW_AT_TI_symbol_name("aux")
	.dwattr $C$DW$48, DW_AT_type(*$C$DW$T$49)
	.dwattr $C$DW$48, DW_AT_location[DW_OP_reg10]

$C$DW$49	.dwtag  DW_TAG_variable
	.dwattr $C$DW$49, DW_AT_name("ts")
	.dwattr $C$DW$49, DW_AT_TI_symbol_name("ts")
	.dwattr $C$DW$49, DW_AT_type(*$C$DW$T$158)
	.dwattr $C$DW$49, DW_AT_location[DW_OP_reg26]

$C$DW$50	.dwtag  DW_TAG_variable
	.dwattr $C$DW$50, DW_AT_name("pub")
	.dwattr $C$DW$50, DW_AT_TI_symbol_name("pub")
	.dwattr $C$DW$50, DW_AT_type(*$C$DW$T$52)
	.dwattr $C$DW$50, DW_AT_location[DW_OP_reg4]

	.dwcfi	cfa_offset, 0

           MVKL    .S2     0x8080e820,B5     ; [B_Sb64P] |50| 
||         STW     .D2T2   B10,*SP++(-8)     ; [B_D64P] |48| 
||         MV      .L2     B4,B10            ; [B_L64P] |48| 
	.dwcfi	cfa_offset, 8
	.dwcfi	save_reg_to_mem, 26, 0

           MV      .L1     A6,A10            ; [A_L64P] |48| 
||         MVKH    .S2     0x8080e820,B5     ; [B_Sb64P] |50| 
||         STDW    .D2T1   A11:A10,*SP++(-8) ; [B_D64P] |48| 

	.dwcfi	cfa_offset, 16
	.dwcfi	save_reg_to_mem, 11, -4
	.dwcfi	save_reg_to_mem, 10, -8
	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_dsp.c",line 50,column 5,is_stmt,isa 0
           CMPEQ   .L2X    A4,B5,B0          ; [B_L64P] |50| 
   [!B0]   B       .S1     $C$L37            ; [A_S64P] |50| 
	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_dsp.c",line 51,column 9,is_stmt,isa 0
$C$DW$51	.dwtag  DW_TAG_TI_branch
	.dwattr $C$DW$51, DW_AT_low_pc(0x00)
	.dwattr $C$DW$51, DW_AT_name("tpf_run")
	.dwattr $C$DW$51, DW_AT_TI_call

   [ B0]   CALL    .S1     tpf_run           ; [A_S64P] |51| 
	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_dsp.c",line 54,column 5,is_stmt,isa 0
   [!B0]   MVKL    .S1     0x811bdcc0,A3     ; [A_S64P] |54| 
   [!B0]   MVKH    .S1     0x811bdcc0,A3     ; [A_S64P] |54| 
	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_dsp.c",line 48,column 1,is_stmt,isa 0
           MV      .L1X    B3,A11            ; [A_L64P] |48| 
	.dwcfi	save_reg_to_reg, 19, 11
	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_dsp.c",line 54,column 5,is_stmt,isa 0
$C$DW$52	.dwtag  DW_TAG_TI_branch
	.dwattr $C$DW$52, DW_AT_low_pc(0x00)
	.dwattr $C$DW$52, DW_AT_TI_call
	.dwattr $C$DW$52, DW_AT_TI_indirect

   [!B0]   CALL    .S2     A3                ; [B_Sb64P] |54| 
	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_dsp.c",line 50,column 5,is_stmt,isa 0
           ; BRANCHCC OCCURS {$C$L37}        ; [] |50| 
;** --------------------------------------------------------------------------*
	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_dsp.c",line 51,column 9,is_stmt,isa 0
           ADDKPC  .S2     $C$RL2,B3,0       ; [B_Sb64P] |51| 
$C$RL2:    ; CALL OCCURS {tpf_run} {0}       ; [] |51| 
;** --------------------------------------------------------------------------*
	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_dsp.c",line 54,column 5,is_stmt,isa 0
           MVKL    .S1     0x811bdcc0,A3     ; [A_S64P] |54| 
           MVKH    .S1     0x811bdcc0,A3     ; [A_S64P] |54| 
	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_dsp.c",line 52,column 9,is_stmt,isa 0
           ZERO    .L1     A4                ; [A_L64P] |52| 
$C$DW$53	.dwtag  DW_TAG_TI_branch
	.dwattr $C$DW$53, DW_AT_low_pc(0x00)
	.dwattr $C$DW$53, DW_AT_TI_call
	.dwattr $C$DW$53, DW_AT_TI_indirect


           CALL    .S2     A3                ; [B_Sb64P] |54| 
||         MVKH    .S1     0x80c80000,A4     ; [A_S64P] |52| 

;** --------------------------------------------------------------------------*
$C$L37:    
	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_dsp.c",line 54,column 5,is_stmt,isa 0
           MV      .L1     A10,A6            ; [A_L64P] |54| 
           MV      .L2     B10,B4            ; [B_L64P] |54| 
           ADDKPC  .S2     $C$RL4,B3,2       ; [B_Sb64P] |54| 
$C$RL4:    ; CALL OCCURS  {0}                ; [] |54| 
;** --------------------------------------------------------------------------*
	.dwpsn	file "D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_dsp.c",line 55,column 1,is_stmt,isa 0
           MV      .L2X    A11,B3            ; [B_L64P] |55| 
	.dwcfi	restore_reg, 19
$C$DW$54	.dwtag  DW_TAG_TI_branch
	.dwattr $C$DW$54, DW_AT_low_pc(0x00)
	.dwattr $C$DW$54, DW_AT_TI_return


           RET     .S2     B3                ; [B_Sb64P] |55| 
||         LDDW    .D2T1   *++SP(8),A11:A10  ; [B_D64P] |55| 

	.dwcfi	cfa_offset, 8
	.dwcfi	restore_reg, 11
	.dwcfi	restore_reg, 10
           LDW     .D2T2   *++SP(8),B10      ; [B_D64P] |55| 
	.dwcfi	cfa_offset, 0
	.dwcfi	restore_reg, 26
           NOP             4                 ; [A_L64P] 
           ; BRANCH OCCURS {B3}              ; [] |55| 
	.dwattr $C$DW$44, DW_AT_TI_end_file("D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_dsp.c")
	.dwattr $C$DW$44, DW_AT_TI_end_line(0x37)
	.dwattr $C$DW$44, DW_AT_TI_end_column(0x01)
	.dwendentry
	.dwendtag $C$DW$44


;******************************************************************************
;* BUILD ATTRIBUTES                                                           *
;******************************************************************************
	.battr "TI", Tag_File, 1, Tag_Long_Precision_Bits(2)
	.battr "TI", Tag_File, 1, Tag_Bitfield_layout(2)
	.battr "TI", Tag_File, 1, Tag_ABI_enum_size(2)
	.battr "c6xabi", Tag_File, 1, Tag_ABI_wchar_t(1)
	.battr "c6xabi", Tag_File, 1, Tag_ABI_array_object_alignment(0)
	.battr "c6xabi", Tag_File, 1, Tag_ABI_array_object_align_expected(0)
	.battr "c6xabi", Tag_File, 1, Tag_ABI_PIC(0)
	.battr "c6xabi", Tag_File, 1, Tag_ABI_PID(0)
	.battr "c6xabi", Tag_File, 1, Tag_ABI_DSBT(0)
	.battr "c6xabi", Tag_File, 1, Tag_ABI_stack_align_needed(0)
	.battr "c6xabi", Tag_File, 1, Tag_ABI_stack_align_preserved(0)
	.battr "TI", Tag_File, 1, Tag_Tramps_Use_SOC(1)

;******************************************************************************
;* TYPE INFORMATION                                                           *
;******************************************************************************

$C$DW$T$39	.dwtag  DW_TAG_enumeration_type
	.dwattr $C$DW$T$39, DW_AT_byte_size(0x04)
$C$DW$55	.dwtag  DW_TAG_enumerator
	.dwattr $C$DW$55, DW_AT_name("TPF_CLS_OTHER")
	.dwattr $C$DW$55, DW_AT_const_value(0x00)
	.dwattr $C$DW$55, DW_AT_decl_file("D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h")
	.dwattr $C$DW$55, DW_AT_decl_line(0x32)
	.dwattr $C$DW$55, DW_AT_decl_column(0x05)

$C$DW$56	.dwtag  DW_TAG_enumerator
	.dwattr $C$DW$56, DW_AT_name("TPF_CLS_SPEED")
	.dwattr $C$DW$56, DW_AT_const_value(0x01)
	.dwattr $C$DW$56, DW_AT_decl_file("D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h")
	.dwattr $C$DW$56, DW_AT_decl_line(0x33)
	.dwattr $C$DW$56, DW_AT_decl_column(0x05)

$C$DW$57	.dwtag  DW_TAG_enumerator
	.dwattr $C$DW$57, DW_AT_name("TPF_CLS_END_SPEED")
	.dwattr $C$DW$57, DW_AT_const_value(0x02)
	.dwattr $C$DW$57, DW_AT_decl_file("D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h")
	.dwattr $C$DW$57, DW_AT_decl_line(0x34)
	.dwattr $C$DW$57, DW_AT_decl_column(0x05)

$C$DW$58	.dwtag  DW_TAG_enumerator
	.dwattr $C$DW$58, DW_AT_name("TPF_CLS_END_ALL")
	.dwattr $C$DW$58, DW_AT_const_value(0x03)
	.dwattr $C$DW$58, DW_AT_decl_file("D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h")
	.dwattr $C$DW$58, DW_AT_decl_line(0x35)
	.dwattr $C$DW$58, DW_AT_decl_column(0x05)

$C$DW$59	.dwtag  DW_TAG_enumerator
	.dwattr $C$DW$59, DW_AT_name("TPF_CLS_NO_OVT")
	.dwattr $C$DW$59, DW_AT_const_value(0x04)
	.dwattr $C$DW$59, DW_AT_decl_file("D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h")
	.dwattr $C$DW$59, DW_AT_decl_line(0x36)
	.dwattr $C$DW$59, DW_AT_decl_column(0x05)

$C$DW$60	.dwtag  DW_TAG_enumerator
	.dwattr $C$DW$60, DW_AT_name("TPF_CLS_END_OVT")
	.dwattr $C$DW$60, DW_AT_const_value(0x05)
	.dwattr $C$DW$60, DW_AT_decl_file("D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h")
	.dwattr $C$DW$60, DW_AT_decl_line(0x37)
	.dwattr $C$DW$60, DW_AT_decl_column(0x05)

	.dwattr $C$DW$T$39, DW_AT_decl_file("D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h")
	.dwattr $C$DW$T$39, DW_AT_decl_line(0x31)
	.dwattr $C$DW$T$39, DW_AT_decl_column(0x06)
	.dwendtag $C$DW$T$39


$C$DW$T$33	.dwtag  DW_TAG_structure_type
	.dwattr $C$DW$T$33, DW_AT_byte_size(0x10)
$C$DW$61	.dwtag  DW_TAG_member
	.dwattr $C$DW$61, DW_AT_type(*$C$DW$T$30)
	.dwattr $C$DW$61, DW_AT_name("id")
	.dwattr $C$DW$61, DW_AT_TI_symbol_name("id")
	.dwattr $C$DW$61, DW_AT_data_member_location[DW_OP_plus_uconst 0x0]
	.dwattr $C$DW$61, DW_AT_accessibility(DW_ACCESS_public)
	.dwattr $C$DW$61, DW_AT_decl_file("D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h")
	.dwattr $C$DW$61, DW_AT_decl_line(0x3b)
	.dwattr $C$DW$61, DW_AT_decl_column(0x0e)

$C$DW$62	.dwtag  DW_TAG_member
	.dwattr $C$DW$62, DW_AT_type(*$C$DW$T$30)
	.dwattr $C$DW$62, DW_AT_name("code")
	.dwattr $C$DW$62, DW_AT_TI_symbol_name("code")
	.dwattr $C$DW$62, DW_AT_data_member_location[DW_OP_plus_uconst 0x4]
	.dwattr $C$DW$62, DW_AT_accessibility(DW_ACCESS_public)
	.dwattr $C$DW$62, DW_AT_decl_file("D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h")
	.dwattr $C$DW$62, DW_AT_decl_line(0x3c)
	.dwattr $C$DW$62, DW_AT_decl_column(0x0e)

$C$DW$63	.dwtag  DW_TAG_member
	.dwattr $C$DW$63, DW_AT_type(*$C$DW$T$32)
	.dwattr $C$DW$63, DW_AT_name("last")
	.dwattr $C$DW$63, DW_AT_TI_symbol_name("last")
	.dwattr $C$DW$63, DW_AT_data_member_location[DW_OP_plus_uconst 0x8]
	.dwattr $C$DW$63, DW_AT_accessibility(DW_ACCESS_public)
	.dwattr $C$DW$63, DW_AT_decl_file("D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h")
	.dwattr $C$DW$63, DW_AT_decl_line(0x3d)
	.dwattr $C$DW$63, DW_AT_decl_column(0x0e)

$C$DW$64	.dwtag  DW_TAG_member
	.dwattr $C$DW$64, DW_AT_type(*$C$DW$T$32)
	.dwattr $C$DW$64, DW_AT_name("streak")
	.dwattr $C$DW$64, DW_AT_TI_symbol_name("streak")
	.dwattr $C$DW$64, DW_AT_data_member_location[DW_OP_plus_uconst 0xc]
	.dwattr $C$DW$64, DW_AT_accessibility(DW_ACCESS_public)
	.dwattr $C$DW$64, DW_AT_decl_file("D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h")
	.dwattr $C$DW$64, DW_AT_decl_line(0x3e)
	.dwattr $C$DW$64, DW_AT_decl_column(0x0e)

	.dwattr $C$DW$T$33, DW_AT_decl_file("D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h")
	.dwattr $C$DW$T$33, DW_AT_decl_line(0x3a)
	.dwattr $C$DW$T$33, DW_AT_decl_column(0x10)
	.dwendtag $C$DW$T$33

$C$DW$T$34	.dwtag  DW_TAG_typedef
	.dwattr $C$DW$T$34, DW_AT_name("tpf_hist_t")
	.dwattr $C$DW$T$34, DW_AT_type(*$C$DW$T$33)
	.dwattr $C$DW$T$34, DW_AT_language(DW_LANG_C)
	.dwattr $C$DW$T$34, DW_AT_decl_file("D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h")
	.dwattr $C$DW$T$34, DW_AT_decl_line(0x3f)
	.dwattr $C$DW$T$34, DW_AT_decl_column(0x03)


$C$DW$T$35	.dwtag  DW_TAG_array_type
	.dwattr $C$DW$T$35, DW_AT_type(*$C$DW$T$34)
	.dwattr $C$DW$T$35, DW_AT_language(DW_LANG_C)
	.dwattr $C$DW$T$35, DW_AT_byte_size(0x100)
$C$DW$65	.dwtag  DW_TAG_subrange_type
	.dwattr $C$DW$65, DW_AT_upper_bound(0x0f)

	.dwendtag $C$DW$T$35

$C$DW$T$41	.dwtag  DW_TAG_pointer_type
	.dwattr $C$DW$T$41, DW_AT_type(*$C$DW$T$34)
	.dwattr $C$DW$T$41, DW_AT_address_class(0x20)


$C$DW$T$36	.dwtag  DW_TAG_structure_type
	.dwattr $C$DW$T$36, DW_AT_byte_size(0x110)
$C$DW$66	.dwtag  DW_TAG_member
	.dwattr $C$DW$66, DW_AT_type(*$C$DW$T$32)
	.dwattr $C$DW$66, DW_AT_name("magic")
	.dwattr $C$DW$66, DW_AT_TI_symbol_name("magic")
	.dwattr $C$DW$66, DW_AT_data_member_location[DW_OP_plus_uconst 0x0]
	.dwattr $C$DW$66, DW_AT_accessibility(DW_ACCESS_public)
	.dwattr $C$DW$66, DW_AT_decl_file("D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h")
	.dwattr $C$DW$66, DW_AT_decl_line(0x42)
	.dwattr $C$DW$66, DW_AT_decl_column(0x10)

$C$DW$67	.dwtag  DW_TAG_member
	.dwattr $C$DW$67, DW_AT_type(*$C$DW$T$32)
	.dwattr $C$DW$67, DW_AT_name("magic_inv")
	.dwattr $C$DW$67, DW_AT_TI_symbol_name("magic_inv")
	.dwattr $C$DW$67, DW_AT_data_member_location[DW_OP_plus_uconst 0x4]
	.dwattr $C$DW$67, DW_AT_accessibility(DW_ACCESS_public)
	.dwattr $C$DW$67, DW_AT_decl_file("D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h")
	.dwattr $C$DW$67, DW_AT_decl_line(0x43)
	.dwattr $C$DW$67, DW_AT_decl_column(0x10)

$C$DW$68	.dwtag  DW_TAG_member
	.dwattr $C$DW$68, DW_AT_type(*$C$DW$T$32)
	.dwattr $C$DW$68, DW_AT_name("now")
	.dwattr $C$DW$68, DW_AT_TI_symbol_name("now")
	.dwattr $C$DW$68, DW_AT_data_member_location[DW_OP_plus_uconst 0x8]
	.dwattr $C$DW$68, DW_AT_accessibility(DW_ACCESS_public)
	.dwattr $C$DW$68, DW_AT_decl_file("D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h")
	.dwattr $C$DW$68, DW_AT_decl_line(0x44)
	.dwattr $C$DW$68, DW_AT_decl_column(0x10)

$C$DW$69	.dwtag  DW_TAG_member
	.dwattr $C$DW$69, DW_AT_type(*$C$DW$T$30)
	.dwattr $C$DW$69, DW_AT_name("last_limit")
	.dwattr $C$DW$69, DW_AT_TI_symbol_name("last_limit")
	.dwattr $C$DW$69, DW_AT_data_member_location[DW_OP_plus_uconst 0xc]
	.dwattr $C$DW$69, DW_AT_accessibility(DW_ACCESS_public)
	.dwattr $C$DW$69, DW_AT_decl_file("D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h")
	.dwattr $C$DW$69, DW_AT_decl_line(0x45)
	.dwattr $C$DW$69, DW_AT_decl_column(0x10)

$C$DW$70	.dwtag  DW_TAG_member
	.dwattr $C$DW$70, DW_AT_type(*$C$DW$T$35)
	.dwattr $C$DW$70, DW_AT_name("hist")
	.dwattr $C$DW$70, DW_AT_TI_symbol_name("hist")
	.dwattr $C$DW$70, DW_AT_data_member_location[DW_OP_plus_uconst 0x10]
	.dwattr $C$DW$70, DW_AT_accessibility(DW_ACCESS_public)
	.dwattr $C$DW$70, DW_AT_decl_file("D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h")
	.dwattr $C$DW$70, DW_AT_decl_line(0x46)
	.dwattr $C$DW$70, DW_AT_decl_column(0x10)

	.dwattr $C$DW$T$36, DW_AT_decl_file("D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h")
	.dwattr $C$DW$T$36, DW_AT_decl_line(0x41)
	.dwattr $C$DW$T$36, DW_AT_decl_column(0x10)
	.dwendtag $C$DW$T$36

$C$DW$T$43	.dwtag  DW_TAG_typedef
	.dwattr $C$DW$T$43, DW_AT_name("tpf_state_t")
	.dwattr $C$DW$T$43, DW_AT_type(*$C$DW$T$36)
	.dwattr $C$DW$T$43, DW_AT_language(DW_LANG_C)
	.dwattr $C$DW$T$43, DW_AT_decl_file("D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h")
	.dwattr $C$DW$T$43, DW_AT_decl_line(0x47)
	.dwattr $C$DW$T$43, DW_AT_decl_column(0x03)

$C$DW$T$44	.dwtag  DW_TAG_pointer_type
	.dwattr $C$DW$T$44, DW_AT_type(*$C$DW$T$43)
	.dwattr $C$DW$T$44, DW_AT_address_class(0x20)


$C$DW$T$37	.dwtag  DW_TAG_structure_type
	.dwattr $C$DW$T$37, DW_AT_byte_size(0x40)
$C$DW$71	.dwtag  DW_TAG_member
	.dwattr $C$DW$71, DW_AT_type(*$C$DW$T$32)
	.dwattr $C$DW$71, DW_AT_name("magic")
	.dwattr $C$DW$71, DW_AT_TI_symbol_name("magic")
	.dwattr $C$DW$71, DW_AT_data_member_location[DW_OP_plus_uconst 0x0]
	.dwattr $C$DW$71, DW_AT_accessibility(DW_ACCESS_public)
	.dwattr $C$DW$71, DW_AT_decl_file("D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h")
	.dwattr $C$DW$71, DW_AT_decl_line(0x4a)
	.dwattr $C$DW$71, DW_AT_decl_column(0x0e)

$C$DW$72	.dwtag  DW_TAG_member
	.dwattr $C$DW$72, DW_AT_type(*$C$DW$T$32)
	.dwattr $C$DW$72, DW_AT_name("calls")
	.dwattr $C$DW$72, DW_AT_TI_symbol_name("calls")
	.dwattr $C$DW$72, DW_AT_data_member_location[DW_OP_plus_uconst 0x4]
	.dwattr $C$DW$72, DW_AT_accessibility(DW_ACCESS_public)
	.dwattr $C$DW$72, DW_AT_decl_file("D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h")
	.dwattr $C$DW$72, DW_AT_decl_line(0x4b)
	.dwattr $C$DW$72, DW_AT_decl_column(0x0e)

$C$DW$73	.dwtag  DW_TAG_member
	.dwattr $C$DW$73, DW_AT_type(*$C$DW$T$32)
	.dwattr $C$DW$73, DW_AT_name("in_recs")
	.dwattr $C$DW$73, DW_AT_TI_symbol_name("in_recs")
	.dwattr $C$DW$73, DW_AT_data_member_location[DW_OP_plus_uconst 0x8]
	.dwattr $C$DW$73, DW_AT_accessibility(DW_ACCESS_public)
	.dwattr $C$DW$73, DW_AT_decl_file("D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h")
	.dwattr $C$DW$73, DW_AT_decl_line(0x4c)
	.dwattr $C$DW$73, DW_AT_decl_column(0x0e)

$C$DW$74	.dwtag  DW_TAG_member
	.dwattr $C$DW$74, DW_AT_type(*$C$DW$T$32)
	.dwattr $C$DW$74, DW_AT_name("out_recs")
	.dwattr $C$DW$74, DW_AT_TI_symbol_name("out_recs")
	.dwattr $C$DW$74, DW_AT_data_member_location[DW_OP_plus_uconst 0xc]
	.dwattr $C$DW$74, DW_AT_accessibility(DW_ACCESS_public)
	.dwattr $C$DW$74, DW_AT_decl_file("D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h")
	.dwattr $C$DW$74, DW_AT_decl_line(0x4d)
	.dwattr $C$DW$74, DW_AT_decl_column(0x0e)

$C$DW$75	.dwtag  DW_TAG_member
	.dwattr $C$DW$75, DW_AT_type(*$C$DW$T$32)
	.dwattr $C$DW$75, DW_AT_name("drop_r1")
	.dwattr $C$DW$75, DW_AT_TI_symbol_name("drop_r1")
	.dwattr $C$DW$75, DW_AT_data_member_location[DW_OP_plus_uconst 0x10]
	.dwattr $C$DW$75, DW_AT_accessibility(DW_ACCESS_public)
	.dwattr $C$DW$75, DW_AT_decl_file("D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h")
	.dwattr $C$DW$75, DW_AT_decl_line(0x4e)
	.dwattr $C$DW$75, DW_AT_decl_column(0x0e)

$C$DW$76	.dwtag  DW_TAG_member
	.dwattr $C$DW$76, DW_AT_type(*$C$DW$T$32)
	.dwattr $C$DW$76, DW_AT_name("drop_r2")
	.dwattr $C$DW$76, DW_AT_TI_symbol_name("drop_r2")
	.dwattr $C$DW$76, DW_AT_data_member_location[DW_OP_plus_uconst 0x14]
	.dwattr $C$DW$76, DW_AT_accessibility(DW_ACCESS_public)
	.dwattr $C$DW$76, DW_AT_decl_file("D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h")
	.dwattr $C$DW$76, DW_AT_decl_line(0x4f)
	.dwattr $C$DW$76, DW_AT_decl_column(0x0e)

$C$DW$77	.dwtag  DW_TAG_member
	.dwattr $C$DW$77, DW_AT_type(*$C$DW$T$32)
	.dwattr $C$DW$77, DW_AT_name("failopen")
	.dwattr $C$DW$77, DW_AT_TI_symbol_name("failopen")
	.dwattr $C$DW$77, DW_AT_data_member_location[DW_OP_plus_uconst 0x18]
	.dwattr $C$DW$77, DW_AT_accessibility(DW_ACCESS_public)
	.dwattr $C$DW$77, DW_AT_decl_file("D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h")
	.dwattr $C$DW$77, DW_AT_decl_line(0x50)
	.dwattr $C$DW$77, DW_AT_decl_column(0x0e)

$C$DW$78	.dwtag  DW_TAG_member
	.dwattr $C$DW$78, DW_AT_type(*$C$DW$T$30)
	.dwattr $C$DW$78, DW_AT_name("last_limit")
	.dwattr $C$DW$78, DW_AT_TI_symbol_name("last_limit")
	.dwattr $C$DW$78, DW_AT_data_member_location[DW_OP_plus_uconst 0x1c]
	.dwattr $C$DW$78, DW_AT_accessibility(DW_ACCESS_public)
	.dwattr $C$DW$78, DW_AT_decl_file("D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h")
	.dwattr $C$DW$78, DW_AT_decl_line(0x51)
	.dwattr $C$DW$78, DW_AT_decl_column(0x0e)

$C$DW$79	.dwtag  DW_TAG_member
	.dwattr $C$DW$79, DW_AT_type(*$C$DW$T$32)
	.dwattr $C$DW$79, DW_AT_name("v_bits")
	.dwattr $C$DW$79, DW_AT_TI_symbol_name("v_bits")
	.dwattr $C$DW$79, DW_AT_data_member_location[DW_OP_plus_uconst 0x20]
	.dwattr $C$DW$79, DW_AT_accessibility(DW_ACCESS_public)
	.dwattr $C$DW$79, DW_AT_decl_file("D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h")
	.dwattr $C$DW$79, DW_AT_decl_line(0x52)
	.dwattr $C$DW$79, DW_AT_decl_column(0x0e)

$C$DW$80	.dwtag  DW_TAG_member
	.dwattr $C$DW$80, DW_AT_type(*$C$DW$T$32)
	.dwattr $C$DW$80, DW_AT_name("v_valid")
	.dwattr $C$DW$80, DW_AT_TI_symbol_name("v_valid")
	.dwattr $C$DW$80, DW_AT_data_member_location[DW_OP_plus_uconst 0x24]
	.dwattr $C$DW$80, DW_AT_accessibility(DW_ACCESS_public)
	.dwattr $C$DW$80, DW_AT_decl_file("D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h")
	.dwattr $C$DW$80, DW_AT_decl_line(0x53)
	.dwattr $C$DW$80, DW_AT_decl_column(0x0e)

$C$DW$81	.dwtag  DW_TAG_member
	.dwattr $C$DW$81, DW_AT_type(*$C$DW$T$32)
	.dwattr $C$DW$81, DW_AT_name("last_in")
	.dwattr $C$DW$81, DW_AT_TI_symbol_name("last_in")
	.dwattr $C$DW$81, DW_AT_data_member_location[DW_OP_plus_uconst 0x28]
	.dwattr $C$DW$81, DW_AT_accessibility(DW_ACCESS_public)
	.dwattr $C$DW$81, DW_AT_decl_file("D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h")
	.dwattr $C$DW$81, DW_AT_decl_line(0x54)
	.dwattr $C$DW$81, DW_AT_decl_column(0x0e)

$C$DW$82	.dwtag  DW_TAG_member
	.dwattr $C$DW$82, DW_AT_type(*$C$DW$T$32)
	.dwattr $C$DW$82, DW_AT_name("last_out")
	.dwattr $C$DW$82, DW_AT_TI_symbol_name("last_out")
	.dwattr $C$DW$82, DW_AT_data_member_location[DW_OP_plus_uconst 0x2c]
	.dwattr $C$DW$82, DW_AT_accessibility(DW_ACCESS_public)
	.dwattr $C$DW$82, DW_AT_decl_file("D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h")
	.dwattr $C$DW$82, DW_AT_decl_line(0x55)
	.dwattr $C$DW$82, DW_AT_decl_column(0x0e)

$C$DW$83	.dwtag  DW_TAG_member
	.dwattr $C$DW$83, DW_AT_type(*$C$DW$T$30)
	.dwattr $C$DW$83, DW_AT_name("last_drop_code")
	.dwattr $C$DW$83, DW_AT_TI_symbol_name("last_drop_code")
	.dwattr $C$DW$83, DW_AT_data_member_location[DW_OP_plus_uconst 0x30]
	.dwattr $C$DW$83, DW_AT_accessibility(DW_ACCESS_public)
	.dwattr $C$DW$83, DW_AT_decl_file("D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h")
	.dwattr $C$DW$83, DW_AT_decl_line(0x56)
	.dwattr $C$DW$83, DW_AT_decl_column(0x0e)

$C$DW$84	.dwtag  DW_TAG_member
	.dwattr $C$DW$84, DW_AT_type(*$C$DW$T$32)
	.dwattr $C$DW$84, DW_AT_name("unconfirmed")
	.dwattr $C$DW$84, DW_AT_TI_symbol_name("unconfirmed")
	.dwattr $C$DW$84, DW_AT_data_member_location[DW_OP_plus_uconst 0x34]
	.dwattr $C$DW$84, DW_AT_accessibility(DW_ACCESS_public)
	.dwattr $C$DW$84, DW_AT_decl_file("D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h")
	.dwattr $C$DW$84, DW_AT_decl_line(0x57)
	.dwattr $C$DW$84, DW_AT_decl_column(0x0e)

$C$DW$85	.dwtag  DW_TAG_member
	.dwattr $C$DW$85, DW_AT_type(*$C$DW$T$32)
	.dwattr $C$DW$85, DW_AT_name("version")
	.dwattr $C$DW$85, DW_AT_TI_symbol_name("version")
	.dwattr $C$DW$85, DW_AT_data_member_location[DW_OP_plus_uconst 0x38]
	.dwattr $C$DW$85, DW_AT_accessibility(DW_ACCESS_public)
	.dwattr $C$DW$85, DW_AT_decl_file("D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h")
	.dwattr $C$DW$85, DW_AT_decl_line(0x58)
	.dwattr $C$DW$85, DW_AT_decl_column(0x0e)

$C$DW$86	.dwtag  DW_TAG_member
	.dwattr $C$DW$86, DW_AT_type(*$C$DW$T$32)
	.dwattr $C$DW$86, DW_AT_name("ts")
	.dwattr $C$DW$86, DW_AT_TI_symbol_name("ts")
	.dwattr $C$DW$86, DW_AT_data_member_location[DW_OP_plus_uconst 0x3c]
	.dwattr $C$DW$86, DW_AT_accessibility(DW_ACCESS_public)
	.dwattr $C$DW$86, DW_AT_decl_file("D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h")
	.dwattr $C$DW$86, DW_AT_decl_line(0x59)
	.dwattr $C$DW$86, DW_AT_decl_column(0x0e)

	.dwattr $C$DW$T$37, DW_AT_decl_file("D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h")
	.dwattr $C$DW$T$37, DW_AT_decl_line(0x49)
	.dwattr $C$DW$T$37, DW_AT_decl_column(0x10)
	.dwendtag $C$DW$T$37

$C$DW$T$46	.dwtag  DW_TAG_typedef
	.dwattr $C$DW$T$46, DW_AT_name("tpf_telem_t")
	.dwattr $C$DW$T$46, DW_AT_type(*$C$DW$T$37)
	.dwattr $C$DW$T$46, DW_AT_language(DW_LANG_C)
	.dwattr $C$DW$T$46, DW_AT_decl_file("D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_core.h")
	.dwattr $C$DW$T$46, DW_AT_decl_line(0x5a)
	.dwattr $C$DW$T$46, DW_AT_decl_column(0x03)

$C$DW$T$47	.dwtag  DW_TAG_pointer_type
	.dwattr $C$DW$T$47, DW_AT_type(*$C$DW$T$46)
	.dwattr $C$DW$T$47, DW_AT_address_class(0x20)


$C$DW$T$38	.dwtag  DW_TAG_structure_type
	.dwattr $C$DW$T$38, DW_AT_byte_size(0x10)
$C$DW$87	.dwtag  DW_TAG_member
	.dwattr $C$DW$87, DW_AT_type(*$C$DW$T$16)
	.dwattr $C$DW$87, DW_AT_name("__max_align1")
	.dwattr $C$DW$87, DW_AT_TI_symbol_name("__max_align1")
	.dwattr $C$DW$87, DW_AT_data_member_location[DW_OP_plus_uconst 0x0]
	.dwattr $C$DW$87, DW_AT_accessibility(DW_ACCESS_public)
	.dwattr $C$DW$87, DW_AT_decl_file("D:\tools_dl\ti-cgt-c6000\ti-cgt-c6000_8.3.12\include\sys/_types.h")
	.dwattr $C$DW$87, DW_AT_decl_line(0x7b)
	.dwattr $C$DW$87, DW_AT_decl_column(0x0c)

$C$DW$88	.dwtag  DW_TAG_member
	.dwattr $C$DW$88, DW_AT_type(*$C$DW$T$20)
	.dwattr $C$DW$88, DW_AT_name("__max_align2")
	.dwattr $C$DW$88, DW_AT_TI_symbol_name("__max_align2")
	.dwattr $C$DW$88, DW_AT_data_member_location[DW_OP_plus_uconst 0x8]
	.dwattr $C$DW$88, DW_AT_accessibility(DW_ACCESS_public)
	.dwattr $C$DW$88, DW_AT_decl_file("D:\tools_dl\ti-cgt-c6000\ti-cgt-c6000_8.3.12\include\sys/_types.h")
	.dwattr $C$DW$88, DW_AT_decl_line(0x7c)
	.dwattr $C$DW$88, DW_AT_decl_column(0x0e)

	.dwattr $C$DW$T$38, DW_AT_decl_file("D:\tools_dl\ti-cgt-c6000\ti-cgt-c6000_8.3.12\include\sys/_types.h")
	.dwattr $C$DW$T$38, DW_AT_decl_line(0x7a)
	.dwattr $C$DW$T$38, DW_AT_decl_column(0x10)
	.dwendtag $C$DW$T$38

$C$DW$T$48	.dwtag  DW_TAG_typedef
	.dwattr $C$DW$T$48, DW_AT_name("__max_align_t")
	.dwattr $C$DW$T$48, DW_AT_type(*$C$DW$T$38)
	.dwattr $C$DW$T$48, DW_AT_language(DW_LANG_C)
	.dwattr $C$DW$T$48, DW_AT_decl_file("D:\tools_dl\ti-cgt-c6000\ti-cgt-c6000_8.3.12\include\sys/_types.h")
	.dwattr $C$DW$T$48, DW_AT_decl_line(0x7d)
	.dwattr $C$DW$T$48, DW_AT_decl_column(0x03)

$C$DW$T$2	.dwtag  DW_TAG_unspecified_type
	.dwattr $C$DW$T$2, DW_AT_name("void")

$C$DW$T$3	.dwtag  DW_TAG_pointer_type
	.dwattr $C$DW$T$3, DW_AT_type(*$C$DW$T$2)
	.dwattr $C$DW$T$3, DW_AT_address_class(0x20)

$C$DW$T$49	.dwtag  DW_TAG_const_type
	.dwattr $C$DW$T$49, DW_AT_type(*$C$DW$T$3)


$C$DW$T$55	.dwtag  DW_TAG_subroutine_type
	.dwattr $C$DW$T$55, DW_AT_language(DW_LANG_C)
$C$DW$89	.dwtag  DW_TAG_formal_parameter
	.dwattr $C$DW$89, DW_AT_type(*$C$DW$T$52)

$C$DW$90	.dwtag  DW_TAG_formal_parameter
	.dwattr $C$DW$90, DW_AT_type(*$C$DW$T$52)

$C$DW$91	.dwtag  DW_TAG_formal_parameter
	.dwattr $C$DW$91, DW_AT_type(*$C$DW$T$3)

	.dwendtag $C$DW$T$55

$C$DW$T$56	.dwtag  DW_TAG_pointer_type
	.dwattr $C$DW$T$56, DW_AT_type(*$C$DW$T$55)
	.dwattr $C$DW$T$56, DW_AT_address_class(0x20)

$C$DW$T$57	.dwtag  DW_TAG_typedef
	.dwattr $C$DW$T$57, DW_AT_name("publish_fn_t")
	.dwattr $C$DW$T$57, DW_AT_type(*$C$DW$T$56)
	.dwattr $C$DW$T$57, DW_AT_language(DW_LANG_C)
	.dwattr $C$DW$T$57, DW_AT_decl_file("D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_dsp.c")
	.dwattr $C$DW$T$57, DW_AT_decl_line(0x19)
	.dwattr $C$DW$T$57, DW_AT_decl_column(0x10)


$C$DW$T$58	.dwtag  DW_TAG_subroutine_type
	.dwattr $C$DW$T$58, DW_AT_language(DW_LANG_C)
$C$DW$92	.dwtag  DW_TAG_formal_parameter
	.dwattr $C$DW$92, DW_AT_type(*$C$DW$T$3)

$C$DW$93	.dwtag  DW_TAG_formal_parameter
	.dwattr $C$DW$93, DW_AT_type(*$C$DW$T$32)

$C$DW$94	.dwtag  DW_TAG_formal_parameter
	.dwattr $C$DW$94, DW_AT_type(*$C$DW$T$32)

	.dwendtag $C$DW$T$58

$C$DW$T$59	.dwtag  DW_TAG_pointer_type
	.dwattr $C$DW$T$59, DW_AT_type(*$C$DW$T$58)
	.dwattr $C$DW$T$59, DW_AT_address_class(0x20)

$C$DW$T$60	.dwtag  DW_TAG_typedef
	.dwattr $C$DW$T$60, DW_AT_name("bcache_wbinv_fn_t")
	.dwattr $C$DW$T$60, DW_AT_type(*$C$DW$T$59)
	.dwattr $C$DW$T$60, DW_AT_language(DW_LANG_C)
	.dwattr $C$DW$T$60, DW_AT_decl_file("D:\FF3.5 firmware mods\_github_staging\IPMA\mods_build\lane3_dsp_plausibility\src\tpf_dsp.c")
	.dwattr $C$DW$T$60, DW_AT_decl_line(0x1a)
	.dwattr $C$DW$T$60, DW_AT_decl_column(0x10)

$C$DW$T$4	.dwtag  DW_TAG_base_type
	.dwattr $C$DW$T$4, DW_AT_encoding(DW_ATE_boolean)
	.dwattr $C$DW$T$4, DW_AT_name("bool")
	.dwattr $C$DW$T$4, DW_AT_byte_size(0x01)

$C$DW$T$5	.dwtag  DW_TAG_base_type
	.dwattr $C$DW$T$5, DW_AT_encoding(DW_ATE_signed_char)
	.dwattr $C$DW$T$5, DW_AT_name("signed char")
	.dwattr $C$DW$T$5, DW_AT_byte_size(0x01)

$C$DW$T$61	.dwtag  DW_TAG_typedef
	.dwattr $C$DW$T$61, DW_AT_name("__int8_t")
	.dwattr $C$DW$T$61, DW_AT_type(*$C$DW$T$5)
	.dwattr $C$DW$T$61, DW_AT_language(DW_LANG_C)
	.dwattr $C$DW$T$61, DW_AT_decl_file("D:\tools_dl\ti-cgt-c6000\ti-cgt-c6000_8.3.12\include\machine/_types.h")
	.dwattr $C$DW$T$61, DW_AT_decl_line(0x5f)
	.dwattr $C$DW$T$61, DW_AT_decl_column(0x16)

$C$DW$T$62	.dwtag  DW_TAG_typedef
	.dwattr $C$DW$T$62, DW_AT_name("__int_least8_t")
	.dwattr $C$DW$T$62, DW_AT_type(*$C$DW$T$61)
	.dwattr $C$DW$T$62, DW_AT_language(DW_LANG_C)
	.dwattr $C$DW$T$62, DW_AT_decl_file("D:\tools_dl\ti-cgt-c6000\ti-cgt-c6000_8.3.12\include\machine/_types.h")
	.dwattr $C$DW$T$62, DW_AT_decl_line(0x78)
	.dwattr $C$DW$T$62, DW_AT_decl_column(0x12)

$C$DW$T$63	.dwtag  DW_TAG_typedef
	.dwattr $C$DW$T$63, DW_AT_name("int_least8_t")
	.dwattr $C$DW$T$63, DW_AT_type(*$C$DW$T$62)
	.dwattr $C$DW$T$63, DW_AT_language(DW_LANG_C)
	.dwattr $C$DW$T$63, DW_AT_decl_file("D:\tools_dl\ti-cgt-c6000\ti-cgt-c6000_8.3.12\include\sys/stdint.h")
	.dwattr $C$DW$T$63, DW_AT_decl_line(0x2a)
	.dwattr $C$DW$T$63, DW_AT_decl_column(0x19)

$C$DW$T$64	.dwtag  DW_TAG_typedef
	.dwattr $C$DW$T$64, DW_AT_name("int8_t")
	.dwattr $C$DW$T$64, DW_AT_type(*$C$DW$T$61)
	.dwattr $C$DW$T$64, DW_AT_language(DW_LANG_C)
	.dwattr $C$DW$T$64, DW_AT_decl_file("D:\tools_dl\ti-cgt-c6000\ti-cgt-c6000_8.3.12\include\sys/_stdint.h")
	.dwattr $C$DW$T$64, DW_AT_decl_line(0x25)
	.dwattr $C$DW$T$64, DW_AT_decl_column(0x13)

$C$DW$T$6	.dwtag  DW_TAG_base_type
	.dwattr $C$DW$T$6, DW_AT_encoding(DW_ATE_unsigned_char)
	.dwattr $C$DW$T$6, DW_AT_name("unsigned char")
	.dwattr $C$DW$T$6, DW_AT_byte_size(0x01)

$C$DW$T$65	.dwtag  DW_TAG_typedef
	.dwattr $C$DW$T$65, DW_AT_name("__uint8_t")
	.dwattr $C$DW$T$65, DW_AT_type(*$C$DW$T$6)
	.dwattr $C$DW$T$65, DW_AT_language(DW_LANG_C)
	.dwattr $C$DW$T$65, DW_AT_decl_file("D:\tools_dl\ti-cgt-c6000\ti-cgt-c6000_8.3.12\include\machine/_types.h")
	.dwattr $C$DW$T$65, DW_AT_decl_line(0x60)
	.dwattr $C$DW$T$65, DW_AT_decl_column(0x18)

$C$DW$T$66	.dwtag  DW_TAG_typedef
	.dwattr $C$DW$T$66, DW_AT_name("__sa_family_t")
	.dwattr $C$DW$T$66, DW_AT_type(*$C$DW$T$65)
	.dwattr $C$DW$T$66, DW_AT_language(DW_LANG_C)
	.dwattr $C$DW$T$66, DW_AT_decl_file("D:\tools_dl\ti-cgt-c6000\ti-cgt-c6000_8.3.12\include\sys/_types.h")
	.dwattr $C$DW$T$66, DW_AT_decl_line(0x47)
	.dwattr $C$DW$T$66, DW_AT_decl_column(0x13)

$C$DW$T$67	.dwtag  DW_TAG_typedef
	.dwattr $C$DW$T$67, DW_AT_name("__uint_least8_t")
	.dwattr $C$DW$T$67, DW_AT_type(*$C$DW$T$65)
	.dwattr $C$DW$T$67, DW_AT_language(DW_LANG_C)
	.dwattr $C$DW$T$67, DW_AT_decl_file("D:\tools_dl\ti-cgt-c6000\ti-cgt-c6000_8.3.12\include\machine/_types.h")
	.dwattr $C$DW$T$67, DW_AT_decl_line(0x8d)
	.dwattr $C$DW$T$67, DW_AT_decl_column(0x13)

$C$DW$T$68	.dwtag  DW_TAG_typedef
	.dwattr $C$DW$T$68, DW_AT_name("uint_least8_t")
	.dwattr $C$DW$T$68, DW_AT_type(*$C$DW$T$67)
	.dwattr $C$DW$T$68, DW_AT_language(DW_LANG_C)
	.dwattr $C$DW$T$68, DW_AT_decl_file("D:\tools_dl\ti-cgt-c6000\ti-cgt-c6000_8.3.12\include\sys/stdint.h")
	.dwattr $C$DW$T$68, DW_AT_decl_line(0x2f)
	.dwattr $C$DW$T$68, DW_AT_decl_column(0x1a)

$C$DW$T$69	.dwtag  DW_TAG_typedef
	.dwattr $C$DW$T$69, DW_AT_name("uint8_t")
	.dwattr $C$DW$T$69, DW_AT_type(*$C$DW$T$65)
	.dwattr $C$DW$T$69, DW_AT_language(DW_LANG_C)
	.dwattr $C$DW$T$69, DW_AT_decl_file("D:\tools_dl\ti-cgt-c6000\ti-cgt-c6000_8.3.12\include\sys/_stdint.h")
	.dwattr $C$DW$T$69, DW_AT_decl_line(0x3b)
	.dwattr $C$DW$T$69, DW_AT_decl_column(0x14)

$C$DW$T$7	.dwtag  DW_TAG_base_type
	.dwattr $C$DW$T$7, DW_AT_encoding(DW_ATE_signed_char)
	.dwattr $C$DW$T$7, DW_AT_name("wchar_t")
	.dwattr $C$DW$T$7, DW_AT_byte_size(0x02)

$C$DW$T$8	.dwtag  DW_TAG_base_type
	.dwattr $C$DW$T$8, DW_AT_encoding(DW_ATE_signed)
	.dwattr $C$DW$T$8, DW_AT_name("short")
	.dwattr $C$DW$T$8, DW_AT_byte_size(0x02)

$C$DW$T$70	.dwtag  DW_TAG_typedef
	.dwattr $C$DW$T$70, DW_AT_name("__int16_t")
	.dwattr $C$DW$T$70, DW_AT_type(*$C$DW$T$8)
	.dwattr $C$DW$T$70, DW_AT_language(DW_LANG_C)
	.dwattr $C$DW$T$70, DW_AT_decl_file("D:\tools_dl\ti-cgt-c6000\ti-cgt-c6000_8.3.12\include\machine/_types.h")
	.dwattr $C$DW$T$70, DW_AT_decl_line(0x61)
	.dwattr $C$DW$T$70, DW_AT_decl_column(0x11)

$C$DW$T$71	.dwtag  DW_TAG_typedef
	.dwattr $C$DW$T$71, DW_AT_name("__int_least16_t")
	.dwattr $C$DW$T$71, DW_AT_type(*$C$DW$T$70)
	.dwattr $C$DW$T$71, DW_AT_language(DW_LANG_C)
	.dwattr $C$DW$T$71, DW_AT_decl_file("D:\tools_dl\ti-cgt-c6000\ti-cgt-c6000_8.3.12\include\machine/_types.h")
	.dwattr $C$DW$T$71, DW_AT_decl_line(0x79)
	.dwattr $C$DW$T$71, DW_AT_decl_column(0x13)

$C$DW$T$72	.dwtag  DW_TAG_typedef
	.dwattr $C$DW$T$72, DW_AT_name("int_least16_t")
	.dwattr $C$DW$T$72, DW_AT_type(*$C$DW$T$71)
	.dwattr $C$DW$T$72, DW_AT_language(DW_LANG_C)
	.dwattr $C$DW$T$72, DW_AT_decl_file("D:\tools_dl\ti-cgt-c6000\ti-cgt-c6000_8.3.12\include\sys/stdint.h")
	.dwattr $C$DW$T$72, DW_AT_decl_line(0x2b)
	.dwattr $C$DW$T$72, DW_AT_decl_column(0x1a)

$C$DW$T$73	.dwtag  DW_TAG_typedef
	.dwattr $C$DW$T$73, DW_AT_name("int16_t")
	.dwattr $C$DW$T$73, DW_AT_type(*$C$DW$T$70)
	.dwattr $C$DW$T$73, DW_AT_language(DW_LANG_C)
	.dwattr $C$DW$T$73, DW_AT_decl_file("D:\tools_dl\ti-cgt-c6000\ti-cgt-c6000_8.3.12\include\sys/_stdint.h")
	.dwattr $C$DW$T$73, DW_AT_decl_line(0x2b)
	.dwattr $C$DW$T$73, DW_AT_decl_column(0x14)

$C$DW$T$9	.dwtag  DW_TAG_base_type
	.dwattr $C$DW$T$9, DW_AT_encoding(DW_ATE_unsigned)
	.dwattr $C$DW$T$9, DW_AT_name("unsigned short")
	.dwattr $C$DW$T$9, DW_AT_byte_size(0x02)

$C$DW$T$74	.dwtag  DW_TAG_typedef
	.dwattr $C$DW$T$74, DW_AT_name("___wchar_t")
	.dwattr $C$DW$T$74, DW_AT_type(*$C$DW$T$9)
	.dwattr $C$DW$T$74, DW_AT_language(DW_LANG_C)
	.dwattr $C$DW$T$74, DW_AT_decl_file("D:\tools_dl\ti-cgt-c6000\ti-cgt-c6000_8.3.12\include\machine/_types.h")
	.dwattr $C$DW$T$74, DW_AT_decl_line(0x96)
	.dwattr $C$DW$T$74, DW_AT_decl_column(0x1a)

$C$DW$T$75	.dwtag  DW_TAG_typedef
	.dwattr $C$DW$T$75, DW_AT_name("__uint16_t")
	.dwattr $C$DW$T$75, DW_AT_type(*$C$DW$T$9)
	.dwattr $C$DW$T$75, DW_AT_language(DW_LANG_C)
	.dwattr $C$DW$T$75, DW_AT_decl_file("D:\tools_dl\ti-cgt-c6000\ti-cgt-c6000_8.3.12\include\machine/_types.h")
	.dwattr $C$DW$T$75, DW_AT_decl_line(0x62)
	.dwattr $C$DW$T$75, DW_AT_decl_column(0x19)

$C$DW$T$76	.dwtag  DW_TAG_typedef
	.dwattr $C$DW$T$76, DW_AT_name("__mode_t")
	.dwattr $C$DW$T$76, DW_AT_type(*$C$DW$T$75)
	.dwattr $C$DW$T$76, DW_AT_language(DW_LANG_C)
	.dwattr $C$DW$T$76, DW_AT_decl_file("D:\tools_dl\ti-cgt-c6000\ti-cgt-c6000_8.3.12\include\sys/_types.h")
	.dwattr $C$DW$T$76, DW_AT_decl_line(0x3a)
	.dwattr $C$DW$T$76, DW_AT_decl_column(0x14)

$C$DW$T$77	.dwtag  DW_TAG_typedef
	.dwattr $C$DW$T$77, DW_AT_name("__uint_least16_t")
	.dwattr $C$DW$T$77, DW_AT_type(*$C$DW$T$75)
	.dwattr $C$DW$T$77, DW_AT_language(DW_LANG_C)
	.dwattr $C$DW$T$77, DW_AT_decl_file("D:\tools_dl\ti-cgt-c6000\ti-cgt-c6000_8.3.12\include\machine/_types.h")
	.dwattr $C$DW$T$77, DW_AT_decl_line(0x8e)
	.dwattr $C$DW$T$77, DW_AT_decl_column(0x14)

$C$DW$T$78	.dwtag  DW_TAG_typedef
	.dwattr $C$DW$T$78, DW_AT_name("__char16_t")
	.dwattr $C$DW$T$78, DW_AT_type(*$C$DW$T$77)
	.dwattr $C$DW$T$78, DW_AT_language(DW_LANG_C)
	.dwattr $C$DW$T$78, DW_AT_decl_file("D:\tools_dl\ti-cgt-c6000\ti-cgt-c6000_8.3.12\include\sys/_types.h")
	.dwattr $C$DW$T$78, DW_AT_decl_line(0x71)
	.dwattr $C$DW$T$78, DW_AT_decl_column(0x1a)

$C$DW$T$79	.dwtag  DW_TAG_typedef
	.dwattr $C$DW$T$79, DW_AT_name("uint_least16_t")
	.dwattr $C$DW$T$79, DW_AT_type(*$C$DW$T$77)
	.dwattr $C$DW$T$79, DW_AT_language(DW_LANG_C)
	.dwattr $C$DW$T$79, DW_AT_decl_file("D:\tools_dl\ti-cgt-c6000\ti-cgt-c6000_8.3.12\include\sys/stdint.h")
	.dwattr $C$DW$T$79, DW_AT_decl_line(0x30)
	.dwattr $C$DW$T$79, DW_AT_decl_column(0x1a)

$C$DW$T$80	.dwtag  DW_TAG_typedef
	.dwattr $C$DW$T$80, DW_AT_name("uint16_t")
	.dwattr $C$DW$T$80, DW_AT_type(*$C$DW$T$75)
	.dwattr $C$DW$T$80, DW_AT_language(DW_LANG_C)
	.dwattr $C$DW$T$80, DW_AT_decl_file("D:\tools_dl\ti-cgt-c6000\ti-cgt-c6000_8.3.12\include\sys/_stdint.h")
	.dwattr $C$DW$T$80, DW_AT_decl_line(0x41)
	.dwattr $C$DW$T$80, DW_AT_decl_column(0x15)

$C$DW$T$10	.dwtag  DW_TAG_base_type
	.dwattr $C$DW$T$10, DW_AT_encoding(DW_ATE_signed)
	.dwattr $C$DW$T$10, DW_AT_name("int")
	.dwattr $C$DW$T$10, DW_AT_byte_size(0x04)

$C$DW$T$81	.dwtag  DW_TAG_typedef
	.dwattr $C$DW$T$81, DW_AT_name("_Mbstatet")
	.dwattr $C$DW$T$81, DW_AT_type(*$C$DW$T$10)
	.dwattr $C$DW$T$81, DW_AT_language(DW_LANG_C)
	.dwattr $C$DW$T$81, DW_AT_decl_file("D:\tools_dl\ti-cgt-c6000\ti-cgt-c6000_8.3.12\include\sys/_types.h")
	.dwattr $C$DW$T$81, DW_AT_decl_line(0x8f)
	.dwattr $C$DW$T$81, DW_AT_decl_column(0x0d)

$C$DW$T$82	.dwtag  DW_TAG_typedef
	.dwattr $C$DW$T$82, DW_AT_name("__mbstate_t")
	.dwattr $C$DW$T$82, DW_AT_type(*$C$DW$T$81)
	.dwattr $C$DW$T$82, DW_AT_language(DW_LANG_C)
	.dwattr $C$DW$T$82, DW_AT_decl_file("D:\tools_dl\ti-cgt-c6000\ti-cgt-c6000_8.3.12\include\sys/_types.h")
	.dwattr $C$DW$T$82, DW_AT_decl_line(0x92)
	.dwattr $C$DW$T$82, DW_AT_decl_column(0x13)

$C$DW$T$83	.dwtag  DW_TAG_typedef
	.dwattr $C$DW$T$83, DW_AT_name("__accmode_t")
	.dwattr $C$DW$T$83, DW_AT_type(*$C$DW$T$10)
	.dwattr $C$DW$T$83, DW_AT_language(DW_LANG_C)
	.dwattr $C$DW$T$83, DW_AT_decl_file("D:\tools_dl\ti-cgt-c6000\ti-cgt-c6000_8.3.12\include\sys/_types.h")
	.dwattr $C$DW$T$83, DW_AT_decl_line(0x3b)
	.dwattr $C$DW$T$83, DW_AT_decl_column(0x0e)

$C$DW$T$87	.dwtag  DW_TAG_typedef
	.dwattr $C$DW$T$87, DW_AT_name("__cpulevel_t")
	.dwattr $C$DW$T$87, DW_AT_type(*$C$DW$T$10)
	.dwattr $C$DW$T$87, DW_AT_language(DW_LANG_C)
	.dwattr $C$DW$T$87, DW_AT_decl_file("D:\tools_dl\ti-cgt-c6000\ti-cgt-c6000_8.3.12\include\sys/_types.h")
	.dwattr $C$DW$T$87, DW_AT_decl_line(0x50)
	.dwattr $C$DW$T$87, DW_AT_decl_column(0x0e)

$C$DW$T$88	.dwtag  DW_TAG_typedef
	.dwattr $C$DW$T$88, DW_AT_name("__cpusetid_t")
	.dwattr $C$DW$T$88, DW_AT_type(*$C$DW$T$10)
	.dwattr $C$DW$T$88, DW_AT_language(DW_LANG_C)
	.dwattr $C$DW$T$88, DW_AT_decl_file("D:\tools_dl\ti-cgt-c6000\ti-cgt-c6000_8.3.12\include\sys/_types.h")
	.dwattr $C$DW$T$88, DW_AT_decl_line(0x51)
	.dwattr $C$DW$T$88, DW_AT_decl_column(0x0e)

$C$DW$T$89	.dwtag  DW_TAG_typedef
	.dwattr $C$DW$T$89, DW_AT_name("__cpuwhich_t")
	.dwattr $C$DW$T$89, DW_AT_type(*$C$DW$T$10)
	.dwattr $C$DW$T$89, DW_AT_language(DW_LANG_C)
	.dwattr $C$DW$T$89, DW_AT_decl_file("D:\tools_dl\ti-cgt-c6000\ti-cgt-c6000_8.3.12\include\sys/_types.h")
	.dwattr $C$DW$T$89, DW_AT_decl_line(0x4f)
	.dwattr $C$DW$T$89, DW_AT_decl_column(0x0e)

$C$DW$T$90	.dwtag  DW_TAG_typedef
	.dwattr $C$DW$T$90, DW_AT_name("__ct_rune_t")
	.dwattr $C$DW$T$90, DW_AT_type(*$C$DW$T$10)
	.dwattr $C$DW$T$90, DW_AT_language(DW_LANG_C)
	.dwattr $C$DW$T$90, DW_AT_decl_file("D:\tools_dl\ti-cgt-c6000\ti-cgt-c6000_8.3.12\include\sys/_types.h")
	.dwattr $C$DW$T$90, DW_AT_decl_line(0x69)
	.dwattr $C$DW$T$90, DW_AT_decl_column(0x0e)

$C$DW$T$91	.dwtag  DW_TAG_typedef
	.dwattr $C$DW$T$91, DW_AT_name("__rune_t")
	.dwattr $C$DW$T$91, DW_AT_type(*$C$DW$T$90)
	.dwattr $C$DW$T$91, DW_AT_language(DW_LANG_C)
	.dwattr $C$DW$T$91, DW_AT_decl_file("D:\tools_dl\ti-cgt-c6000\ti-cgt-c6000_8.3.12\include\sys/_types.h")
	.dwattr $C$DW$T$91, DW_AT_decl_line(0x6c)
	.dwattr $C$DW$T$91, DW_AT_decl_column(0x15)

$C$DW$T$92	.dwtag  DW_TAG_typedef
	.dwattr $C$DW$T$92, DW_AT_name("__wint_t")
	.dwattr $C$DW$T$92, DW_AT_type(*$C$DW$T$90)
	.dwattr $C$DW$T$92, DW_AT_language(DW_LANG_C)
	.dwattr $C$DW$T$92, DW_AT_decl_file("D:\tools_dl\ti-cgt-c6000\ti-cgt-c6000_8.3.12\include\sys/_types.h")
	.dwattr $C$DW$T$92, DW_AT_decl_line(0x6d)
	.dwattr $C$DW$T$92, DW_AT_decl_column(0x15)

$C$DW$T$29	.dwtag  DW_TAG_typedef
	.dwattr $C$DW$T$29, DW_AT_name("__int32_t")
	.dwattr $C$DW$T$29, DW_AT_type(*$C$DW$T$10)
	.dwattr $C$DW$T$29, DW_AT_language(DW_LANG_C)
	.dwattr $C$DW$T$29, DW_AT_decl_file("D:\tools_dl\ti-cgt-c6000\ti-cgt-c6000_8.3.12\include\machine/_types.h")
	.dwattr $C$DW$T$29, DW_AT_decl_line(0x63)
	.dwattr $C$DW$T$29, DW_AT_decl_column(0x0f)

$C$DW$T$93	.dwtag  DW_TAG_typedef
	.dwattr $C$DW$T$93, DW_AT_name("__blksize_t")
	.dwattr $C$DW$T$93, DW_AT_type(*$C$DW$T$29)
	.dwattr $C$DW$T$93, DW_AT_language(DW_LANG_C)
	.dwattr $C$DW$T$93, DW_AT_decl_file("D:\tools_dl\ti-cgt-c6000\ti-cgt-c6000_8.3.12\include\sys/_types.h")
	.dwattr $C$DW$T$93, DW_AT_decl_line(0x2f)
	.dwattr $C$DW$T$93, DW_AT_decl_column(0x13)

$C$DW$T$94	.dwtag  DW_TAG_typedef
	.dwattr $C$DW$T$94, DW_AT_name("__clockid_t")
	.dwattr $C$DW$T$94, DW_AT_type(*$C$DW$T$29)
	.dwattr $C$DW$T$94, DW_AT_language(DW_LANG_C)
	.dwattr $C$DW$T$94, DW_AT_decl_file("D:\tools_dl\ti-cgt-c6000\ti-cgt-c6000_8.3.12\include\sys/_types.h")
	.dwattr $C$DW$T$94, DW_AT_decl_line(0x31)
	.dwattr $C$DW$T$94, DW_AT_decl_column(0x13)

$C$DW$T$95	.dwtag  DW_TAG_typedef
	.dwattr $C$DW$T$95, DW_AT_name("__critical_t")
	.dwattr $C$DW$T$95, DW_AT_type(*$C$DW$T$29)
	.dwattr $C$DW$T$95, DW_AT_language(DW_LANG_C)
	.dwattr $C$DW$T$95, DW_AT_decl_file("D:\tools_dl\ti-cgt-c6000\ti-cgt-c6000_8.3.12\include\machine/_types.h")
	.dwattr $C$DW$T$95, DW_AT_decl_line(0x6e)
	.dwattr $C$DW$T$95, DW_AT_decl_column(0x13)

$C$DW$T$96	.dwtag  DW_TAG_typedef
	.dwattr $C$DW$T$96, DW_AT_name("__int_fast16_t")
	.dwattr $C$DW$T$96, DW_AT_type(*$C$DW$T$29)
	.dwattr $C$DW$T$96, DW_AT_language(DW_LANG_C)
	.dwattr $C$DW$T$96, DW_AT_decl_file("D:\tools_dl\ti-cgt-c6000\ti-cgt-c6000_8.3.12\include\machine/_types.h")
	.dwattr $C$DW$T$96, DW_AT_decl_line(0x75)
	.dwattr $C$DW$T$96, DW_AT_decl_column(0x13)

$C$DW$T$97	.dwtag  DW_TAG_typedef
	.dwattr $C$DW$T$97, DW_AT_name("int_fast16_t")
	.dwattr $C$DW$T$97, DW_AT_type(*$C$DW$T$96)
	.dwattr $C$DW$T$97, DW_AT_language(DW_LANG_C)
	.dwattr $C$DW$T$97, DW_AT_decl_file("D:\tools_dl\ti-cgt-c6000\ti-cgt-c6000_8.3.12\include\sys/stdint.h")
	.dwattr $C$DW$T$97, DW_AT_decl_line(0x35)
	.dwattr $C$DW$T$97, DW_AT_decl_column(0x19)

$C$DW$T$98	.dwtag  DW_TAG_typedef
	.dwattr $C$DW$T$98, DW_AT_name("__int_fast32_t")
	.dwattr $C$DW$T$98, DW_AT_type(*$C$DW$T$29)
	.dwattr $C$DW$T$98, DW_AT_language(DW_LANG_C)
	.dwattr $C$DW$T$98, DW_AT_decl_file("D:\tools_dl\ti-cgt-c6000\ti-cgt-c6000_8.3.12\include\machine/_types.h")
	.dwattr $C$DW$T$98, DW_AT_decl_line(0x76)
	.dwattr $C$DW$T$98, DW_AT_decl_column(0x13)

$C$DW$T$99	.dwtag  DW_TAG_typedef
	.dwattr $C$DW$T$99, DW_AT_name("int_fast32_t")
	.dwattr $C$DW$T$99, DW_AT_type(*$C$DW$T$98)
	.dwattr $C$DW$T$99, DW_AT_language(DW_LANG_C)
	.dwattr $C$DW$T$99, DW_AT_decl_file("D:\tools_dl\ti-cgt-c6000\ti-cgt-c6000_8.3.12\include\sys/stdint.h")
	.dwattr $C$DW$T$99, DW_AT_decl_line(0x36)
	.dwattr $C$DW$T$99, DW_AT_decl_column(0x19)

$C$DW$T$100	.dwtag  DW_TAG_typedef
	.dwattr $C$DW$T$100, DW_AT_name("__int_fast8_t")
	.dwattr $C$DW$T$100, DW_AT_type(*$C$DW$T$29)
	.dwattr $C$DW$T$100, DW_AT_language(DW_LANG_C)
	.dwattr $C$DW$T$100, DW_AT_decl_file("D:\tools_dl\ti-cgt-c6000\ti-cgt-c6000_8.3.12\include\machine/_types.h")
	.dwattr $C$DW$T$100, DW_AT_decl_line(0x74)
	.dwattr $C$DW$T$100, DW_AT_decl_column(0x13)

$C$DW$T$101	.dwtag  DW_TAG_typedef
	.dwattr $C$DW$T$101, DW_AT_name("int_fast8_t")
	.dwattr $C$DW$T$101, DW_AT_type(*$C$DW$T$100)
	.dwattr $C$DW$T$101, DW_AT_language(DW_LANG_C)
	.dwattr $C$DW$T$101, DW_AT_decl_file("D:\tools_dl\ti-cgt-c6000\ti-cgt-c6000_8.3.12\include\sys/stdint.h")
	.dwattr $C$DW$T$101, DW_AT_decl_line(0x34)
	.dwattr $C$DW$T$101, DW_AT_decl_column(0x18)

$C$DW$T$102	.dwtag  DW_TAG_typedef
	.dwattr $C$DW$T$102, DW_AT_name("__int_least32_t")
	.dwattr $C$DW$T$102, DW_AT_type(*$C$DW$T$29)
	.dwattr $C$DW$T$102, DW_AT_language(DW_LANG_C)
	.dwattr $C$DW$T$102, DW_AT_decl_file("D:\tools_dl\ti-cgt-c6000\ti-cgt-c6000_8.3.12\include\machine/_types.h")
	.dwattr $C$DW$T$102, DW_AT_decl_line(0x7a)
	.dwattr $C$DW$T$102, DW_AT_decl_column(0x13)

$C$DW$T$103	.dwtag  DW_TAG_typedef
	.dwattr $C$DW$T$103, DW_AT_name("int_least32_t")
	.dwattr $C$DW$T$103, DW_AT_type(*$C$DW$T$102)
	.dwattr $C$DW$T$103, DW_AT_language(DW_LANG_C)
	.dwattr $C$DW$T$103, DW_AT_decl_file("D:\tools_dl\ti-cgt-c6000\ti-cgt-c6000_8.3.12\include\sys/stdint.h")
	.dwattr $C$DW$T$103, DW_AT_decl_line(0x2c)
	.dwattr $C$DW$T$103, DW_AT_decl_column(0x1a)

$C$DW$T$104	.dwtag  DW_TAG_typedef
	.dwattr $C$DW$T$104, DW_AT_name("__intfptr_t")
	.dwattr $C$DW$T$104, DW_AT_type(*$C$DW$T$29)
	.dwattr $C$DW$T$104, DW_AT_language(DW_LANG_C)
	.dwattr $C$DW$T$104, DW_AT_decl_file("D:\tools_dl\ti-cgt-c6000\ti-cgt-c6000_8.3.12\include\machine/_types.h")
	.dwattr $C$DW$T$104, DW_AT_decl_line(0x71)
	.dwattr $C$DW$T$104, DW_AT_decl_column(0x13)

$C$DW$T$105	.dwtag  DW_TAG_typedef
	.dwattr $C$DW$T$105, DW_AT_name("__intptr_t")
	.dwattr $C$DW$T$105, DW_AT_type(*$C$DW$T$29)
	.dwattr $C$DW$T$105, DW_AT_language(DW_LANG_C)
	.dwattr $C$DW$T$105, DW_AT_decl_file("D:\tools_dl\ti-cgt-c6000\ti-cgt-c6000_8.3.12\include\machine/_types.h")
	.dwattr $C$DW$T$105, DW_AT_decl_line(0x73)
	.dwattr $C$DW$T$105, DW_AT_decl_column(0x13)

$C$DW$T$106	.dwtag  DW_TAG_typedef
	.dwattr $C$DW$T$106, DW_AT_name("intptr_t")
	.dwattr $C$DW$T$106, DW_AT_type(*$C$DW$T$105)
	.dwattr $C$DW$T$106, DW_AT_language(DW_LANG_C)
	.dwattr $C$DW$T$106, DW_AT_decl_file("D:\tools_dl\ti-cgt-c6000\ti-cgt-c6000_8.3.12\include\sys/_stdint.h")
	.dwattr $C$DW$T$106, DW_AT_decl_line(0x50)
	.dwattr $C$DW$T$106, DW_AT_decl_column(0x15)

$C$DW$T$107	.dwtag  DW_TAG_typedef
	.dwattr $C$DW$T$107, DW_AT_name("__lwpid_t")
	.dwattr $C$DW$T$107, DW_AT_type(*$C$DW$T$29)
	.dwattr $C$DW$T$107, DW_AT_language(DW_LANG_C)
	.dwattr $C$DW$T$107, DW_AT_decl_file("D:\tools_dl\ti-cgt-c6000\ti-cgt-c6000_8.3.12\include\sys/_types.h")
	.dwattr $C$DW$T$107, DW_AT_decl_line(0x39)
	.dwattr $C$DW$T$107, DW_AT_decl_column(0x13)

$C$DW$T$108	.dwtag  DW_TAG_typedef
	.dwattr $C$DW$T$108, DW_AT_name("__pid_t")
	.dwattr $C$DW$T$108, DW_AT_type(*$C$DW$T$29)
	.dwattr $C$DW$T$108, DW_AT_language(DW_LANG_C)
	.dwattr $C$DW$T$108, DW_AT_decl_file("D:\tools_dl\ti-cgt-c6000\ti-cgt-c6000_8.3.12\include\sys/_types.h")
	.dwattr $C$DW$T$108, DW_AT_decl_line(0x40)
	.dwattr $C$DW$T$108, DW_AT_decl_column(0x13)

$C$DW$T$109	.dwtag  DW_TAG_typedef
	.dwattr $C$DW$T$109, DW_AT_name("__ptrdiff_t")
	.dwattr $C$DW$T$109, DW_AT_type(*$C$DW$T$29)
	.dwattr $C$DW$T$109, DW_AT_language(DW_LANG_C)
	.dwattr $C$DW$T$109, DW_AT_decl_file("D:\tools_dl\ti-cgt-c6000\ti-cgt-c6000_8.3.12\include\machine/_types.h")
	.dwattr $C$DW$T$109, DW_AT_decl_line(0x7c)
	.dwattr $C$DW$T$109, DW_AT_decl_column(0x13)

$C$DW$T$110	.dwtag  DW_TAG_typedef
	.dwattr $C$DW$T$110, DW_AT_name("__register_t")
	.dwattr $C$DW$T$110, DW_AT_type(*$C$DW$T$29)
	.dwattr $C$DW$T$110, DW_AT_language(DW_LANG_C)
	.dwattr $C$DW$T$110, DW_AT_decl_file("D:\tools_dl\ti-cgt-c6000\ti-cgt-c6000_8.3.12\include\machine/_types.h")
	.dwattr $C$DW$T$110, DW_AT_decl_line(0x7d)
	.dwattr $C$DW$T$110, DW_AT_decl_column(0x13)

$C$DW$T$111	.dwtag  DW_TAG_typedef
	.dwattr $C$DW$T$111, DW_AT_name("__segsz_t")
	.dwattr $C$DW$T$111, DW_AT_type(*$C$DW$T$29)
	.dwattr $C$DW$T$111, DW_AT_language(DW_LANG_C)
	.dwattr $C$DW$T$111, DW_AT_decl_file("D:\tools_dl\ti-cgt-c6000\ti-cgt-c6000_8.3.12\include\machine/_types.h")
	.dwattr $C$DW$T$111, DW_AT_decl_line(0x7e)
	.dwattr $C$DW$T$111, DW_AT_decl_column(0x13)

$C$DW$T$112	.dwtag  DW_TAG_typedef
	.dwattr $C$DW$T$112, DW_AT_name("__ssize_t")
	.dwattr $C$DW$T$112, DW_AT_type(*$C$DW$T$29)
	.dwattr $C$DW$T$112, DW_AT_language(DW_LANG_C)
	.dwattr $C$DW$T$112, DW_AT_decl_file("D:\tools_dl\ti-cgt-c6000\ti-cgt-c6000_8.3.12\include\machine/_types.h")
	.dwattr $C$DW$T$112, DW_AT_decl_line(0x80)
	.dwattr $C$DW$T$112, DW_AT_decl_column(0x13)

$C$DW$T$30	.dwtag  DW_TAG_typedef
	.dwattr $C$DW$T$30, DW_AT_name("int32_t")
	.dwattr $C$DW$T$30, DW_AT_type(*$C$DW$T$29)
	.dwattr $C$DW$T$30, DW_AT_language(DW_LANG_C)
	.dwattr $C$DW$T$30, DW_AT_decl_file("D:\tools_dl\ti-cgt-c6000\ti-cgt-c6000_8.3.12\include\sys/_stdint.h")
	.dwattr $C$DW$T$30, DW_AT_decl_line(0x30)
	.dwattr $C$DW$T$30, DW_AT_decl_column(0x14)

$C$DW$T$115	.dwtag  DW_TAG_typedef
	.dwattr $C$DW$T$115, DW_AT_name("__key_t")
	.dwattr $C$DW$T$115, DW_AT_type(*$C$DW$T$10)
	.dwattr $C$DW$T$115, DW_AT_language(DW_LANG_C)
	.dwattr $C$DW$T$115, DW_AT_decl_file("D:\tools_dl\ti-cgt-c6000\ti-cgt-c6000_8.3.12\include\sys/_types.h")
	.dwattr $C$DW$T$115, DW_AT_decl_line(0x38)
	.dwattr $C$DW$T$115, DW_AT_decl_column(0x0f)

$C$DW$T$116	.dwtag  DW_TAG_typedef
	.dwattr $C$DW$T$116, DW_AT_name("__nl_item")
	.dwattr $C$DW$T$116, DW_AT_type(*$C$DW$T$10)
	.dwattr $C$DW$T$116, DW_AT_language(DW_LANG_C)
	.dwattr $C$DW$T$116, DW_AT_decl_file("D:\tools_dl\ti-cgt-c6000\ti-cgt-c6000_8.3.12\include\sys/_types.h")
	.dwattr $C$DW$T$116, DW_AT_decl_line(0x3c)
	.dwattr $C$DW$T$116, DW_AT_decl_column(0x0e)

$C$DW$T$117	.dwtag  DW_TAG_typedef
	.dwattr $C$DW$T$117, DW_AT_name("__off_t")
	.dwattr $C$DW$T$117, DW_AT_type(*$C$DW$T$10)
	.dwattr $C$DW$T$117, DW_AT_language(DW_LANG_C)
	.dwattr $C$DW$T$117, DW_AT_decl_file("D:\tools_dl\ti-cgt-c6000\ti-cgt-c6000_8.3.12\include\sys/_types.h")
	.dwattr $C$DW$T$117, DW_AT_decl_line(0x3e)
	.dwattr $C$DW$T$117, DW_AT_decl_column(0x15)

$C$DW$T$118	.dwtag  DW_TAG_typedef
	.dwattr $C$DW$T$118, DW_AT_name("__suseconds_t")
	.dwattr $C$DW$T$118, DW_AT_type(*$C$DW$T$10)
	.dwattr $C$DW$T$118, DW_AT_language(DW_LANG_C)
	.dwattr $C$DW$T$118, DW_AT_decl_file("D:\tools_dl\ti-cgt-c6000\ti-cgt-c6000_8.3.12\include\sys/_types.h")
	.dwattr $C$DW$T$118, DW_AT_decl_line(0x4a)
	.dwattr $C$DW$T$118, DW_AT_decl_column(0x0f)

$C$DW$T$11	.dwtag  DW_TAG_base_type
	.dwattr $C$DW$T$11, DW_AT_encoding(DW_ATE_unsigned)
	.dwattr $C$DW$T$11, DW_AT_name("unsigned int")
	.dwattr $C$DW$T$11, DW_AT_byte_size(0x04)

$C$DW$T$31	.dwtag  DW_TAG_typedef
	.dwattr $C$DW$T$31, DW_AT_name("__uint32_t")
	.dwattr $C$DW$T$31, DW_AT_type(*$C$DW$T$11)
	.dwattr $C$DW$T$31, DW_AT_language(DW_LANG_C)
	.dwattr $C$DW$T$31, DW_AT_decl_file("D:\tools_dl\ti-cgt-c6000\ti-cgt-c6000_8.3.12\include\machine/_types.h")
	.dwattr $C$DW$T$31, DW_AT_decl_line(0x64)
	.dwattr $C$DW$T$31, DW_AT_decl_column(0x17)

$C$DW$T$130	.dwtag  DW_TAG_typedef
	.dwattr $C$DW$T$130, DW_AT_name("__clock_t")
	.dwattr $C$DW$T$130, DW_AT_type(*$C$DW$T$31)
	.dwattr $C$DW$T$130, DW_AT_language(DW_LANG_C)
	.dwattr $C$DW$T$130, DW_AT_decl_file("D:\tools_dl\ti-cgt-c6000\ti-cgt-c6000_8.3.12\include\machine/_types.h")
	.dwattr $C$DW$T$130, DW_AT_decl_line(0x6d)
	.dwattr $C$DW$T$130, DW_AT_decl_column(0x14)

$C$DW$T$131	.dwtag  DW_TAG_typedef
	.dwattr $C$DW$T$131, DW_AT_name("__fflags_t")
	.dwattr $C$DW$T$131, DW_AT_type(*$C$DW$T$31)
	.dwattr $C$DW$T$131, DW_AT_language(DW_LANG_C)
	.dwattr $C$DW$T$131, DW_AT_decl_file("D:\tools_dl\ti-cgt-c6000\ti-cgt-c6000_8.3.12\include\sys/_types.h")
	.dwattr $C$DW$T$131, DW_AT_decl_line(0x32)
	.dwattr $C$DW$T$131, DW_AT_decl_column(0x14)

$C$DW$T$132	.dwtag  DW_TAG_typedef
	.dwattr $C$DW$T$132, DW_AT_name("__fixpt_t")
	.dwattr $C$DW$T$132, DW_AT_type(*$C$DW$T$31)
	.dwattr $C$DW$T$132, DW_AT_language(DW_LANG_C)
	.dwattr $C$DW$T$132, DW_AT_decl_file("D:\tools_dl\ti-cgt-c6000\ti-cgt-c6000_8.3.12\include\sys/_types.h")
	.dwattr $C$DW$T$132, DW_AT_decl_line(0x81)
	.dwattr $C$DW$T$132, DW_AT_decl_column(0x14)

$C$DW$T$133	.dwtag  DW_TAG_typedef
	.dwattr $C$DW$T$133, DW_AT_name("__gid_t")
	.dwattr $C$DW$T$133, DW_AT_type(*$C$DW$T$31)
	.dwattr $C$DW$T$133, DW_AT_language(DW_LANG_C)
	.dwattr $C$DW$T$133, DW_AT_decl_file("D:\tools_dl\ti-cgt-c6000\ti-cgt-c6000_8.3.12\include\sys/_types.h")
	.dwattr $C$DW$T$133, DW_AT_decl_line(0x35)
	.dwattr $C$DW$T$133, DW_AT_decl_column(0x14)

$C$DW$T$134	.dwtag  DW_TAG_typedef
	.dwattr $C$DW$T$134, DW_AT_name("__size_t")
	.dwattr $C$DW$T$134, DW_AT_type(*$C$DW$T$31)
	.dwattr $C$DW$T$134, DW_AT_language(DW_LANG_C)
	.dwattr $C$DW$T$134, DW_AT_decl_file("D:\tools_dl\ti-cgt-c6000\ti-cgt-c6000_8.3.12\include\machine/_types.h")
	.dwattr $C$DW$T$134, DW_AT_decl_line(0x7f)
	.dwattr $C$DW$T$134, DW_AT_decl_column(0x14)

$C$DW$T$135	.dwtag  DW_TAG_typedef
	.dwattr $C$DW$T$135, DW_AT_name("__socklen_t")
	.dwattr $C$DW$T$135, DW_AT_type(*$C$DW$T$31)
	.dwattr $C$DW$T$135, DW_AT_language(DW_LANG_C)
	.dwattr $C$DW$T$135, DW_AT_decl_file("D:\tools_dl\ti-cgt-c6000\ti-cgt-c6000_8.3.12\include\sys/_types.h")
	.dwattr $C$DW$T$135, DW_AT_decl_line(0x49)
	.dwattr $C$DW$T$135, DW_AT_decl_column(0x14)

$C$DW$T$136	.dwtag  DW_TAG_typedef
	.dwattr $C$DW$T$136, DW_AT_name("__time_t")
	.dwattr $C$DW$T$136, DW_AT_type(*$C$DW$T$31)
	.dwattr $C$DW$T$136, DW_AT_language(DW_LANG_C)
	.dwattr $C$DW$T$136, DW_AT_decl_file("D:\tools_dl\ti-cgt-c6000\ti-cgt-c6000_8.3.12\include\machine/_types.h")
	.dwattr $C$DW$T$136, DW_AT_decl_line(0x84)
	.dwattr $C$DW$T$136, DW_AT_decl_column(0x19)

$C$DW$T$137	.dwtag  DW_TAG_typedef
	.dwattr $C$DW$T$137, DW_AT_name("__u_register_t")
	.dwattr $C$DW$T$137, DW_AT_type(*$C$DW$T$31)
	.dwattr $C$DW$T$137, DW_AT_language(DW_LANG_C)
	.dwattr $C$DW$T$137, DW_AT_decl_file("D:\tools_dl\ti-cgt-c6000\ti-cgt-c6000_8.3.12\include\machine/_types.h")
	.dwattr $C$DW$T$137, DW_AT_decl_line(0x91)
	.dwattr $C$DW$T$137, DW_AT_decl_column(0x14)

$C$DW$T$138	.dwtag  DW_TAG_typedef
	.dwattr $C$DW$T$138, DW_AT_name("__uid_t")
	.dwattr $C$DW$T$138, DW_AT_type(*$C$DW$T$31)
	.dwattr $C$DW$T$138, DW_AT_language(DW_LANG_C)
	.dwattr $C$DW$T$138, DW_AT_decl_file("D:\tools_dl\ti-cgt-c6000\ti-cgt-c6000_8.3.12\include\sys/_types.h")
	.dwattr $C$DW$T$138, DW_AT_decl_line(0x4d)
	.dwattr $C$DW$T$138, DW_AT_decl_column(0x14)

$C$DW$T$139	.dwtag  DW_TAG_typedef
	.dwattr $C$DW$T$139, DW_AT_name("__uint_fast16_t")
	.dwattr $C$DW$T$139, DW_AT_type(*$C$DW$T$31)
	.dwattr $C$DW$T$139, DW_AT_language(DW_LANG_C)
	.dwattr $C$DW$T$139, DW_AT_decl_file("D:\tools_dl\ti-cgt-c6000\ti-cgt-c6000_8.3.12\include\machine/_types.h")
	.dwattr $C$DW$T$139, DW_AT_decl_line(0x8a)
	.dwattr $C$DW$T$139, DW_AT_decl_column(0x14)

$C$DW$T$140	.dwtag  DW_TAG_typedef
	.dwattr $C$DW$T$140, DW_AT_name("uint_fast16_t")
	.dwattr $C$DW$T$140, DW_AT_type(*$C$DW$T$139)
	.dwattr $C$DW$T$140, DW_AT_language(DW_LANG_C)
	.dwattr $C$DW$T$140, DW_AT_decl_file("D:\tools_dl\ti-cgt-c6000\ti-cgt-c6000_8.3.12\include\sys/stdint.h")
	.dwattr $C$DW$T$140, DW_AT_decl_line(0x3a)
	.dwattr $C$DW$T$140, DW_AT_decl_column(0x1a)

$C$DW$T$141	.dwtag  DW_TAG_typedef
	.dwattr $C$DW$T$141, DW_AT_name("__uint_fast32_t")
	.dwattr $C$DW$T$141, DW_AT_type(*$C$DW$T$31)
	.dwattr $C$DW$T$141, DW_AT_language(DW_LANG_C)
	.dwattr $C$DW$T$141, DW_AT_decl_file("D:\tools_dl\ti-cgt-c6000\ti-cgt-c6000_8.3.12\include\machine/_types.h")
	.dwattr $C$DW$T$141, DW_AT_decl_line(0x8b)
	.dwattr $C$DW$T$141, DW_AT_decl_column(0x14)

$C$DW$T$142	.dwtag  DW_TAG_typedef
	.dwattr $C$DW$T$142, DW_AT_name("uint_fast32_t")
	.dwattr $C$DW$T$142, DW_AT_type(*$C$DW$T$141)
	.dwattr $C$DW$T$142, DW_AT_language(DW_LANG_C)
	.dwattr $C$DW$T$142, DW_AT_decl_file("D:\tools_dl\ti-cgt-c6000\ti-cgt-c6000_8.3.12\include\sys/stdint.h")
	.dwattr $C$DW$T$142, DW_AT_decl_line(0x3b)
	.dwattr $C$DW$T$142, DW_AT_decl_column(0x1a)

$C$DW$T$143	.dwtag  DW_TAG_typedef
	.dwattr $C$DW$T$143, DW_AT_name("__uint_fast8_t")
	.dwattr $C$DW$T$143, DW_AT_type(*$C$DW$T$31)
	.dwattr $C$DW$T$143, DW_AT_language(DW_LANG_C)
	.dwattr $C$DW$T$143, DW_AT_decl_file("D:\tools_dl\ti-cgt-c6000\ti-cgt-c6000_8.3.12\include\machine/_types.h")
	.dwattr $C$DW$T$143, DW_AT_decl_line(0x89)
	.dwattr $C$DW$T$143, DW_AT_decl_column(0x14)

$C$DW$T$144	.dwtag  DW_TAG_typedef
	.dwattr $C$DW$T$144, DW_AT_name("uint_fast8_t")
	.dwattr $C$DW$T$144, DW_AT_type(*$C$DW$T$143)
	.dwattr $C$DW$T$144, DW_AT_language(DW_LANG_C)
	.dwattr $C$DW$T$144, DW_AT_decl_file("D:\tools_dl\ti-cgt-c6000\ti-cgt-c6000_8.3.12\include\sys/stdint.h")
	.dwattr $C$DW$T$144, DW_AT_decl_line(0x39)
	.dwattr $C$DW$T$144, DW_AT_decl_column(0x19)

$C$DW$T$145	.dwtag  DW_TAG_typedef
	.dwattr $C$DW$T$145, DW_AT_name("__uint_least32_t")
	.dwattr $C$DW$T$145, DW_AT_type(*$C$DW$T$31)
	.dwattr $C$DW$T$145, DW_AT_language(DW_LANG_C)
	.dwattr $C$DW$T$145, DW_AT_decl_file("D:\tools_dl\ti-cgt-c6000\ti-cgt-c6000_8.3.12\include\machine/_types.h")
	.dwattr $C$DW$T$145, DW_AT_decl_line(0x8f)
	.dwattr $C$DW$T$145, DW_AT_decl_column(0x14)

$C$DW$T$146	.dwtag  DW_TAG_typedef
	.dwattr $C$DW$T$146, DW_AT_name("__char32_t")
	.dwattr $C$DW$T$146, DW_AT_type(*$C$DW$T$145)
	.dwattr $C$DW$T$146, DW_AT_language(DW_LANG_C)
	.dwattr $C$DW$T$146, DW_AT_decl_file("D:\tools_dl\ti-cgt-c6000\ti-cgt-c6000_8.3.12\include\sys/_types.h")
	.dwattr $C$DW$T$146, DW_AT_decl_line(0x72)
	.dwattr $C$DW$T$146, DW_AT_decl_column(0x1a)

$C$DW$T$147	.dwtag  DW_TAG_typedef
	.dwattr $C$DW$T$147, DW_AT_name("uint_least32_t")
	.dwattr $C$DW$T$147, DW_AT_type(*$C$DW$T$145)
	.dwattr $C$DW$T$147, DW_AT_language(DW_LANG_C)
	.dwattr $C$DW$T$147, DW_AT_decl_file("D:\tools_dl\ti-cgt-c6000\ti-cgt-c6000_8.3.12\include\sys/stdint.h")
	.dwattr $C$DW$T$147, DW_AT_decl_line(0x31)
	.dwattr $C$DW$T$147, DW_AT_decl_column(0x1a)

$C$DW$T$148	.dwtag  DW_TAG_typedef
	.dwattr $C$DW$T$148, DW_AT_name("__uintfptr_t")
	.dwattr $C$DW$T$148, DW_AT_type(*$C$DW$T$31)
	.dwattr $C$DW$T$148, DW_AT_language(DW_LANG_C)
	.dwattr $C$DW$T$148, DW_AT_decl_file("D:\tools_dl\ti-cgt-c6000\ti-cgt-c6000_8.3.12\include\machine/_types.h")
	.dwattr $C$DW$T$148, DW_AT_decl_line(0x86)
	.dwattr $C$DW$T$148, DW_AT_decl_column(0x14)

$C$DW$T$149	.dwtag  DW_TAG_typedef
	.dwattr $C$DW$T$149, DW_AT_name("__uintptr_t")
	.dwattr $C$DW$T$149, DW_AT_type(*$C$DW$T$31)
	.dwattr $C$DW$T$149, DW_AT_language(DW_LANG_C)
	.dwattr $C$DW$T$149, DW_AT_decl_file("D:\tools_dl\ti-cgt-c6000\ti-cgt-c6000_8.3.12\include\machine/_types.h")
	.dwattr $C$DW$T$149, DW_AT_decl_line(0x88)
	.dwattr $C$DW$T$149, DW_AT_decl_column(0x14)

$C$DW$T$150	.dwtag  DW_TAG_typedef
	.dwattr $C$DW$T$150, DW_AT_name("uintptr_t")
	.dwattr $C$DW$T$150, DW_AT_type(*$C$DW$T$149)
	.dwattr $C$DW$T$150, DW_AT_language(DW_LANG_C)
	.dwattr $C$DW$T$150, DW_AT_decl_file("D:\tools_dl\ti-cgt-c6000\ti-cgt-c6000_8.3.12\include\sys/_stdint.h")
	.dwattr $C$DW$T$150, DW_AT_decl_line(0x54)
	.dwattr $C$DW$T$150, DW_AT_decl_column(0x16)

$C$DW$T$151	.dwtag  DW_TAG_typedef
	.dwattr $C$DW$T$151, DW_AT_name("__vm_offset_t")
	.dwattr $C$DW$T$151, DW_AT_type(*$C$DW$T$31)
	.dwattr $C$DW$T$151, DW_AT_language(DW_LANG_C)
	.dwattr $C$DW$T$151, DW_AT_decl_file("D:\tools_dl\ti-cgt-c6000\ti-cgt-c6000_8.3.12\include\machine/_types.h")
	.dwattr $C$DW$T$151, DW_AT_decl_line(0x92)
	.dwattr $C$DW$T$151, DW_AT_decl_column(0x14)

$C$DW$T$152	.dwtag  DW_TAG_typedef
	.dwattr $C$DW$T$152, DW_AT_name("__vm_paddr_t")
	.dwattr $C$DW$T$152, DW_AT_type(*$C$DW$T$31)
	.dwattr $C$DW$T$152, DW_AT_language(DW_LANG_C)
	.dwattr $C$DW$T$152, DW_AT_decl_file("D:\tools_dl\ti-cgt-c6000\ti-cgt-c6000_8.3.12\include\machine/_types.h")
	.dwattr $C$DW$T$152, DW_AT_decl_line(0x93)
	.dwattr $C$DW$T$152, DW_AT_decl_column(0x14)

$C$DW$T$153	.dwtag  DW_TAG_typedef
	.dwattr $C$DW$T$153, DW_AT_name("__vm_size_t")
	.dwattr $C$DW$T$153, DW_AT_type(*$C$DW$T$31)
	.dwattr $C$DW$T$153, DW_AT_language(DW_LANG_C)
	.dwattr $C$DW$T$153, DW_AT_decl_file("D:\tools_dl\ti-cgt-c6000\ti-cgt-c6000_8.3.12\include\machine/_types.h")
	.dwattr $C$DW$T$153, DW_AT_decl_line(0x94)
	.dwattr $C$DW$T$153, DW_AT_decl_column(0x14)

$C$DW$T$32	.dwtag  DW_TAG_typedef
	.dwattr $C$DW$T$32, DW_AT_name("uint32_t")
	.dwattr $C$DW$T$32, DW_AT_type(*$C$DW$T$31)
	.dwattr $C$DW$T$32, DW_AT_language(DW_LANG_C)
	.dwattr $C$DW$T$32, DW_AT_decl_file("D:\tools_dl\ti-cgt-c6000\ti-cgt-c6000_8.3.12\include\sys/_stdint.h")
	.dwattr $C$DW$T$32, DW_AT_decl_line(0x46)
	.dwattr $C$DW$T$32, DW_AT_decl_column(0x15)

$C$DW$T$156	.dwtag  DW_TAG_pointer_type
	.dwattr $C$DW$T$156, DW_AT_type(*$C$DW$T$32)
	.dwattr $C$DW$T$156, DW_AT_address_class(0x20)

$C$DW$T$51	.dwtag  DW_TAG_const_type
	.dwattr $C$DW$T$51, DW_AT_type(*$C$DW$T$32)

$C$DW$T$52	.dwtag  DW_TAG_pointer_type
	.dwattr $C$DW$T$52, DW_AT_type(*$C$DW$T$51)
	.dwattr $C$DW$T$52, DW_AT_address_class(0x20)

$C$DW$T$158	.dwtag  DW_TAG_const_type
	.dwattr $C$DW$T$158, DW_AT_type(*$C$DW$T$52)


$C$DW$T$159	.dwtag  DW_TAG_array_type
	.dwattr $C$DW$T$159, DW_AT_type(*$C$DW$T$51)
	.dwattr $C$DW$T$159, DW_AT_language(DW_LANG_C)
	.dwattr $C$DW$T$159, DW_AT_byte_size(0x20)
$C$DW$95	.dwtag  DW_TAG_subrange_type
	.dwattr $C$DW$95, DW_AT_upper_bound(0x07)

	.dwendtag $C$DW$T$159

$C$DW$T$160	.dwtag  DW_TAG_typedef
	.dwattr $C$DW$T$160, DW_AT_name("__useconds_t")
	.dwattr $C$DW$T$160, DW_AT_type(*$C$DW$T$11)
	.dwattr $C$DW$T$160, DW_AT_language(DW_LANG_C)
	.dwattr $C$DW$T$160, DW_AT_decl_file("D:\tools_dl\ti-cgt-c6000\ti-cgt-c6000_8.3.12\include\sys/_types.h")
	.dwattr $C$DW$T$160, DW_AT_decl_line(0x4e)
	.dwattr $C$DW$T$160, DW_AT_decl_column(0x16)

$C$DW$T$12	.dwtag  DW_TAG_base_type
	.dwattr $C$DW$T$12, DW_AT_encoding(DW_ATE_signed)
	.dwattr $C$DW$T$12, DW_AT_name("__int40_t")
	.dwattr $C$DW$T$12, DW_AT_byte_size(0x08)
	.dwattr $C$DW$T$12, DW_AT_bit_size(0x28)
	.dwattr $C$DW$T$12, DW_AT_bit_offset(0x18)

$C$DW$T$161	.dwtag  DW_TAG_typedef
	.dwattr $C$DW$T$161, DW_AT_name("int40_t")
	.dwattr $C$DW$T$161, DW_AT_type(*$C$DW$T$12)
	.dwattr $C$DW$T$161, DW_AT_language(DW_LANG_C)
	.dwattr $C$DW$T$161, DW_AT_decl_file("D:\tools_dl\ti-cgt-c6000\ti-cgt-c6000_8.3.12\include\_stdint40.h")
	.dwattr $C$DW$T$161, DW_AT_decl_line(0x2c)
	.dwattr $C$DW$T$161, DW_AT_decl_column(0x21)

$C$DW$T$162	.dwtag  DW_TAG_typedef
	.dwattr $C$DW$T$162, DW_AT_name("int_fast40_t")
	.dwattr $C$DW$T$162, DW_AT_type(*$C$DW$T$161)
	.dwattr $C$DW$T$162, DW_AT_language(DW_LANG_C)
	.dwattr $C$DW$T$162, DW_AT_decl_file("D:\tools_dl\ti-cgt-c6000\ti-cgt-c6000_8.3.12\include\_stdint40.h")
	.dwattr $C$DW$T$162, DW_AT_decl_line(0x32)
	.dwattr $C$DW$T$162, DW_AT_decl_column(0x17)

$C$DW$T$163	.dwtag  DW_TAG_typedef
	.dwattr $C$DW$T$163, DW_AT_name("int_least40_t")
	.dwattr $C$DW$T$163, DW_AT_type(*$C$DW$T$161)
	.dwattr $C$DW$T$163, DW_AT_language(DW_LANG_C)
	.dwattr $C$DW$T$163, DW_AT_decl_file("D:\tools_dl\ti-cgt-c6000\ti-cgt-c6000_8.3.12\include\_stdint40.h")
	.dwattr $C$DW$T$163, DW_AT_decl_line(0x2f)
	.dwattr $C$DW$T$163, DW_AT_decl_column(0x17)

$C$DW$T$13	.dwtag  DW_TAG_base_type
	.dwattr $C$DW$T$13, DW_AT_encoding(DW_ATE_unsigned)
	.dwattr $C$DW$T$13, DW_AT_name("unsigned __int40_t")
	.dwattr $C$DW$T$13, DW_AT_byte_size(0x08)
	.dwattr $C$DW$T$13, DW_AT_bit_size(0x28)
	.dwattr $C$DW$T$13, DW_AT_bit_offset(0x18)

$C$DW$T$164	.dwtag  DW_TAG_typedef
	.dwattr $C$DW$T$164, DW_AT_name("uint40_t")
	.dwattr $C$DW$T$164, DW_AT_type(*$C$DW$T$13)
	.dwattr $C$DW$T$164, DW_AT_language(DW_LANG_C)
	.dwattr $C$DW$T$164, DW_AT_decl_file("D:\tools_dl\ti-cgt-c6000\ti-cgt-c6000_8.3.12\include\_stdint40.h")
	.dwattr $C$DW$T$164, DW_AT_decl_line(0x2d)
	.dwattr $C$DW$T$164, DW_AT_decl_column(0x20)

$C$DW$T$165	.dwtag  DW_TAG_typedef
	.dwattr $C$DW$T$165, DW_AT_name("uint_fast40_t")
	.dwattr $C$DW$T$165, DW_AT_type(*$C$DW$T$164)
	.dwattr $C$DW$T$165, DW_AT_language(DW_LANG_C)
	.dwattr $C$DW$T$165, DW_AT_decl_file("D:\tools_dl\ti-cgt-c6000\ti-cgt-c6000_8.3.12\include\_stdint40.h")
	.dwattr $C$DW$T$165, DW_AT_decl_line(0x33)
	.dwattr $C$DW$T$165, DW_AT_decl_column(0x16)

$C$DW$T$166	.dwtag  DW_TAG_typedef
	.dwattr $C$DW$T$166, DW_AT_name("uint_least40_t")
	.dwattr $C$DW$T$166, DW_AT_type(*$C$DW$T$164)
	.dwattr $C$DW$T$166, DW_AT_language(DW_LANG_C)
	.dwattr $C$DW$T$166, DW_AT_decl_file("D:\tools_dl\ti-cgt-c6000\ti-cgt-c6000_8.3.12\include\_stdint40.h")
	.dwattr $C$DW$T$166, DW_AT_decl_line(0x30)
	.dwattr $C$DW$T$166, DW_AT_decl_column(0x16)

$C$DW$T$14	.dwtag  DW_TAG_base_type
	.dwattr $C$DW$T$14, DW_AT_encoding(DW_ATE_signed)
	.dwattr $C$DW$T$14, DW_AT_name("long")
	.dwattr $C$DW$T$14, DW_AT_byte_size(0x04)

$C$DW$T$15	.dwtag  DW_TAG_base_type
	.dwattr $C$DW$T$15, DW_AT_encoding(DW_ATE_unsigned)
	.dwattr $C$DW$T$15, DW_AT_name("unsigned long")
	.dwattr $C$DW$T$15, DW_AT_byte_size(0x04)

$C$DW$T$16	.dwtag  DW_TAG_base_type
	.dwattr $C$DW$T$16, DW_AT_encoding(DW_ATE_signed)
	.dwattr $C$DW$T$16, DW_AT_name("long long")
	.dwattr $C$DW$T$16, DW_AT_byte_size(0x08)

$C$DW$T$167	.dwtag  DW_TAG_typedef
	.dwattr $C$DW$T$167, DW_AT_name("__int64_t")
	.dwattr $C$DW$T$167, DW_AT_type(*$C$DW$T$16)
	.dwattr $C$DW$T$167, DW_AT_language(DW_LANG_C)
	.dwattr $C$DW$T$167, DW_AT_decl_file("D:\tools_dl\ti-cgt-c6000\ti-cgt-c6000_8.3.12\include\machine/_types.h")
	.dwattr $C$DW$T$167, DW_AT_decl_line(0x66)
	.dwattr $C$DW$T$167, DW_AT_decl_column(0x14)

$C$DW$T$168	.dwtag  DW_TAG_typedef
	.dwattr $C$DW$T$168, DW_AT_name("__blkcnt_t")
	.dwattr $C$DW$T$168, DW_AT_type(*$C$DW$T$167)
	.dwattr $C$DW$T$168, DW_AT_language(DW_LANG_C)
	.dwattr $C$DW$T$168, DW_AT_decl_file("D:\tools_dl\ti-cgt-c6000\ti-cgt-c6000_8.3.12\include\sys/_types.h")
	.dwattr $C$DW$T$168, DW_AT_decl_line(0x30)
	.dwattr $C$DW$T$168, DW_AT_decl_column(0x13)

$C$DW$T$169	.dwtag  DW_TAG_typedef
	.dwattr $C$DW$T$169, DW_AT_name("__id_t")
	.dwattr $C$DW$T$169, DW_AT_type(*$C$DW$T$167)
	.dwattr $C$DW$T$169, DW_AT_language(DW_LANG_C)
	.dwattr $C$DW$T$169, DW_AT_decl_file("D:\tools_dl\ti-cgt-c6000\ti-cgt-c6000_8.3.12\include\sys/_types.h")
	.dwattr $C$DW$T$169, DW_AT_decl_line(0x36)
	.dwattr $C$DW$T$169, DW_AT_decl_column(0x13)

$C$DW$T$170	.dwtag  DW_TAG_typedef
	.dwattr $C$DW$T$170, DW_AT_name("__int_fast64_t")
	.dwattr $C$DW$T$170, DW_AT_type(*$C$DW$T$167)
	.dwattr $C$DW$T$170, DW_AT_language(DW_LANG_C)
	.dwattr $C$DW$T$170, DW_AT_decl_file("D:\tools_dl\ti-cgt-c6000\ti-cgt-c6000_8.3.12\include\machine/_types.h")
	.dwattr $C$DW$T$170, DW_AT_decl_line(0x77)
	.dwattr $C$DW$T$170, DW_AT_decl_column(0x13)

$C$DW$T$171	.dwtag  DW_TAG_typedef
	.dwattr $C$DW$T$171, DW_AT_name("int_fast64_t")
	.dwattr $C$DW$T$171, DW_AT_type(*$C$DW$T$170)
	.dwattr $C$DW$T$171, DW_AT_language(DW_LANG_C)
	.dwattr $C$DW$T$171, DW_AT_decl_file("D:\tools_dl\ti-cgt-c6000\ti-cgt-c6000_8.3.12\include\sys/stdint.h")
	.dwattr $C$DW$T$171, DW_AT_decl_line(0x37)
	.dwattr $C$DW$T$171, DW_AT_decl_column(0x19)

$C$DW$T$172	.dwtag  DW_TAG_typedef
	.dwattr $C$DW$T$172, DW_AT_name("__int_least64_t")
	.dwattr $C$DW$T$172, DW_AT_type(*$C$DW$T$167)
	.dwattr $C$DW$T$172, DW_AT_language(DW_LANG_C)
	.dwattr $C$DW$T$172, DW_AT_decl_file("D:\tools_dl\ti-cgt-c6000\ti-cgt-c6000_8.3.12\include\machine/_types.h")
	.dwattr $C$DW$T$172, DW_AT_decl_line(0x7b)
	.dwattr $C$DW$T$172, DW_AT_decl_column(0x13)

$C$DW$T$173	.dwtag  DW_TAG_typedef
	.dwattr $C$DW$T$173, DW_AT_name("int_least64_t")
	.dwattr $C$DW$T$173, DW_AT_type(*$C$DW$T$172)
	.dwattr $C$DW$T$173, DW_AT_language(DW_LANG_C)
	.dwattr $C$DW$T$173, DW_AT_decl_file("D:\tools_dl\ti-cgt-c6000\ti-cgt-c6000_8.3.12\include\sys/stdint.h")
	.dwattr $C$DW$T$173, DW_AT_decl_line(0x2d)
	.dwattr $C$DW$T$173, DW_AT_decl_column(0x1a)

$C$DW$T$174	.dwtag  DW_TAG_typedef
	.dwattr $C$DW$T$174, DW_AT_name("__intmax_t")
	.dwattr $C$DW$T$174, DW_AT_type(*$C$DW$T$167)
	.dwattr $C$DW$T$174, DW_AT_language(DW_LANG_C)
	.dwattr $C$DW$T$174, DW_AT_decl_file("D:\tools_dl\ti-cgt-c6000\ti-cgt-c6000_8.3.12\include\machine/_types.h")
	.dwattr $C$DW$T$174, DW_AT_decl_line(0x72)
	.dwattr $C$DW$T$174, DW_AT_decl_column(0x13)

$C$DW$T$175	.dwtag  DW_TAG_typedef
	.dwattr $C$DW$T$175, DW_AT_name("intmax_t")
	.dwattr $C$DW$T$175, DW_AT_type(*$C$DW$T$174)
	.dwattr $C$DW$T$175, DW_AT_language(DW_LANG_C)
	.dwattr $C$DW$T$175, DW_AT_decl_file("D:\tools_dl\ti-cgt-c6000\ti-cgt-c6000_8.3.12\include\sys/_stdint.h")
	.dwattr $C$DW$T$175, DW_AT_decl_line(0x58)
	.dwattr $C$DW$T$175, DW_AT_decl_column(0x15)

$C$DW$T$176	.dwtag  DW_TAG_typedef
	.dwattr $C$DW$T$176, DW_AT_name("__off64_t")
	.dwattr $C$DW$T$176, DW_AT_type(*$C$DW$T$167)
	.dwattr $C$DW$T$176, DW_AT_language(DW_LANG_C)
	.dwattr $C$DW$T$176, DW_AT_decl_file("D:\tools_dl\ti-cgt-c6000\ti-cgt-c6000_8.3.12\include\sys/_types.h")
	.dwattr $C$DW$T$176, DW_AT_decl_line(0x3f)
	.dwattr $C$DW$T$176, DW_AT_decl_column(0x13)

$C$DW$T$177	.dwtag  DW_TAG_typedef
	.dwattr $C$DW$T$177, DW_AT_name("__rlim_t")
	.dwattr $C$DW$T$177, DW_AT_type(*$C$DW$T$167)
	.dwattr $C$DW$T$177, DW_AT_language(DW_LANG_C)
	.dwattr $C$DW$T$177, DW_AT_decl_file("D:\tools_dl\ti-cgt-c6000\ti-cgt-c6000_8.3.12\include\sys/_types.h")
	.dwattr $C$DW$T$177, DW_AT_decl_line(0x41)
	.dwattr $C$DW$T$177, DW_AT_decl_column(0x13)

$C$DW$T$178	.dwtag  DW_TAG_typedef
	.dwattr $C$DW$T$178, DW_AT_name("int64_t")
	.dwattr $C$DW$T$178, DW_AT_type(*$C$DW$T$167)
	.dwattr $C$DW$T$178, DW_AT_language(DW_LANG_C)
	.dwattr $C$DW$T$178, DW_AT_decl_file("D:\tools_dl\ti-cgt-c6000\ti-cgt-c6000_8.3.12\include\sys/_stdint.h")
	.dwattr $C$DW$T$178, DW_AT_decl_line(0x35)
	.dwattr $C$DW$T$178, DW_AT_decl_column(0x14)

$C$DW$T$17	.dwtag  DW_TAG_base_type
	.dwattr $C$DW$T$17, DW_AT_encoding(DW_ATE_unsigned)
	.dwattr $C$DW$T$17, DW_AT_name("unsigned long long")
	.dwattr $C$DW$T$17, DW_AT_byte_size(0x08)

$C$DW$T$179	.dwtag  DW_TAG_typedef
	.dwattr $C$DW$T$179, DW_AT_name("__uint64_t")
	.dwattr $C$DW$T$179, DW_AT_type(*$C$DW$T$17)
	.dwattr $C$DW$T$179, DW_AT_language(DW_LANG_C)
	.dwattr $C$DW$T$179, DW_AT_decl_file("D:\tools_dl\ti-cgt-c6000\ti-cgt-c6000_8.3.12\include\machine/_types.h")
	.dwattr $C$DW$T$179, DW_AT_decl_line(0x68)
	.dwattr $C$DW$T$179, DW_AT_decl_column(0x1c)

$C$DW$T$180	.dwtag  DW_TAG_typedef
	.dwattr $C$DW$T$180, DW_AT_name("__dev_t")
	.dwattr $C$DW$T$180, DW_AT_type(*$C$DW$T$179)
	.dwattr $C$DW$T$180, DW_AT_language(DW_LANG_C)
	.dwattr $C$DW$T$180, DW_AT_decl_file("D:\tools_dl\ti-cgt-c6000\ti-cgt-c6000_8.3.12\include\sys/_types.h")
	.dwattr $C$DW$T$180, DW_AT_decl_line(0x7f)
	.dwattr $C$DW$T$180, DW_AT_decl_column(0x14)

$C$DW$T$181	.dwtag  DW_TAG_typedef
	.dwattr $C$DW$T$181, DW_AT_name("__fsblkcnt_t")
	.dwattr $C$DW$T$181, DW_AT_type(*$C$DW$T$179)
	.dwattr $C$DW$T$181, DW_AT_language(DW_LANG_C)
	.dwattr $C$DW$T$181, DW_AT_decl_file("D:\tools_dl\ti-cgt-c6000\ti-cgt-c6000_8.3.12\include\sys/_types.h")
	.dwattr $C$DW$T$181, DW_AT_decl_line(0x33)
	.dwattr $C$DW$T$181, DW_AT_decl_column(0x14)

$C$DW$T$182	.dwtag  DW_TAG_typedef
	.dwattr $C$DW$T$182, DW_AT_name("__fsfilcnt_t")
	.dwattr $C$DW$T$182, DW_AT_type(*$C$DW$T$179)
	.dwattr $C$DW$T$182, DW_AT_language(DW_LANG_C)
	.dwattr $C$DW$T$182, DW_AT_decl_file("D:\tools_dl\ti-cgt-c6000\ti-cgt-c6000_8.3.12\include\sys/_types.h")
	.dwattr $C$DW$T$182, DW_AT_decl_line(0x34)
	.dwattr $C$DW$T$182, DW_AT_decl_column(0x14)

$C$DW$T$183	.dwtag  DW_TAG_typedef
	.dwattr $C$DW$T$183, DW_AT_name("__ino_t")
	.dwattr $C$DW$T$183, DW_AT_type(*$C$DW$T$179)
	.dwattr $C$DW$T$183, DW_AT_language(DW_LANG_C)
	.dwattr $C$DW$T$183, DW_AT_decl_file("D:\tools_dl\ti-cgt-c6000\ti-cgt-c6000_8.3.12\include\sys/_types.h")
	.dwattr $C$DW$T$183, DW_AT_decl_line(0x37)
	.dwattr $C$DW$T$183, DW_AT_decl_column(0x14)

$C$DW$T$184	.dwtag  DW_TAG_typedef
	.dwattr $C$DW$T$184, DW_AT_name("__nlink_t")
	.dwattr $C$DW$T$184, DW_AT_type(*$C$DW$T$179)
	.dwattr $C$DW$T$184, DW_AT_language(DW_LANG_C)
	.dwattr $C$DW$T$184, DW_AT_decl_file("D:\tools_dl\ti-cgt-c6000\ti-cgt-c6000_8.3.12\include\sys/_types.h")
	.dwattr $C$DW$T$184, DW_AT_decl_line(0x3d)
	.dwattr $C$DW$T$184, DW_AT_decl_column(0x14)

$C$DW$T$185	.dwtag  DW_TAG_typedef
	.dwattr $C$DW$T$185, DW_AT_name("__uint_fast64_t")
	.dwattr $C$DW$T$185, DW_AT_type(*$C$DW$T$179)
	.dwattr $C$DW$T$185, DW_AT_language(DW_LANG_C)
	.dwattr $C$DW$T$185, DW_AT_decl_file("D:\tools_dl\ti-cgt-c6000\ti-cgt-c6000_8.3.12\include\machine/_types.h")
	.dwattr $C$DW$T$185, DW_AT_decl_line(0x8c)
	.dwattr $C$DW$T$185, DW_AT_decl_column(0x14)

$C$DW$T$186	.dwtag  DW_TAG_typedef
	.dwattr $C$DW$T$186, DW_AT_name("uint_fast64_t")
	.dwattr $C$DW$T$186, DW_AT_type(*$C$DW$T$185)
	.dwattr $C$DW$T$186, DW_AT_language(DW_LANG_C)
	.dwattr $C$DW$T$186, DW_AT_decl_file("D:\tools_dl\ti-cgt-c6000\ti-cgt-c6000_8.3.12\include\sys/stdint.h")
	.dwattr $C$DW$T$186, DW_AT_decl_line(0x3c)
	.dwattr $C$DW$T$186, DW_AT_decl_column(0x1a)

$C$DW$T$187	.dwtag  DW_TAG_typedef
	.dwattr $C$DW$T$187, DW_AT_name("__uint_least64_t")
	.dwattr $C$DW$T$187, DW_AT_type(*$C$DW$T$179)
	.dwattr $C$DW$T$187, DW_AT_language(DW_LANG_C)
	.dwattr $C$DW$T$187, DW_AT_decl_file("D:\tools_dl\ti-cgt-c6000\ti-cgt-c6000_8.3.12\include\machine/_types.h")
	.dwattr $C$DW$T$187, DW_AT_decl_line(0x90)
	.dwattr $C$DW$T$187, DW_AT_decl_column(0x14)

$C$DW$T$188	.dwtag  DW_TAG_typedef
	.dwattr $C$DW$T$188, DW_AT_name("uint_least64_t")
	.dwattr $C$DW$T$188, DW_AT_type(*$C$DW$T$187)
	.dwattr $C$DW$T$188, DW_AT_language(DW_LANG_C)
	.dwattr $C$DW$T$188, DW_AT_decl_file("D:\tools_dl\ti-cgt-c6000\ti-cgt-c6000_8.3.12\include\sys/stdint.h")
	.dwattr $C$DW$T$188, DW_AT_decl_line(0x32)
	.dwattr $C$DW$T$188, DW_AT_decl_column(0x1a)

$C$DW$T$189	.dwtag  DW_TAG_typedef
	.dwattr $C$DW$T$189, DW_AT_name("__uintmax_t")
	.dwattr $C$DW$T$189, DW_AT_type(*$C$DW$T$179)
	.dwattr $C$DW$T$189, DW_AT_language(DW_LANG_C)
	.dwattr $C$DW$T$189, DW_AT_decl_file("D:\tools_dl\ti-cgt-c6000\ti-cgt-c6000_8.3.12\include\machine/_types.h")
	.dwattr $C$DW$T$189, DW_AT_decl_line(0x87)
	.dwattr $C$DW$T$189, DW_AT_decl_column(0x14)

$C$DW$T$190	.dwtag  DW_TAG_typedef
	.dwattr $C$DW$T$190, DW_AT_name("__rman_res_t")
	.dwattr $C$DW$T$190, DW_AT_type(*$C$DW$T$189)
	.dwattr $C$DW$T$190, DW_AT_language(DW_LANG_C)
	.dwattr $C$DW$T$190, DW_AT_decl_file("D:\tools_dl\ti-cgt-c6000\ti-cgt-c6000_8.3.12\include\sys/_types.h")
	.dwattr $C$DW$T$190, DW_AT_decl_line(0x9a)
	.dwattr $C$DW$T$190, DW_AT_decl_column(0x19)

$C$DW$T$191	.dwtag  DW_TAG_typedef
	.dwattr $C$DW$T$191, DW_AT_name("uintmax_t")
	.dwattr $C$DW$T$191, DW_AT_type(*$C$DW$T$189)
	.dwattr $C$DW$T$191, DW_AT_language(DW_LANG_C)
	.dwattr $C$DW$T$191, DW_AT_decl_file("D:\tools_dl\ti-cgt-c6000\ti-cgt-c6000_8.3.12\include\sys/_stdint.h")
	.dwattr $C$DW$T$191, DW_AT_decl_line(0x5c)
	.dwattr $C$DW$T$191, DW_AT_decl_column(0x16)

$C$DW$T$192	.dwtag  DW_TAG_typedef
	.dwattr $C$DW$T$192, DW_AT_name("uint64_t")
	.dwattr $C$DW$T$192, DW_AT_type(*$C$DW$T$179)
	.dwattr $C$DW$T$192, DW_AT_language(DW_LANG_C)
	.dwattr $C$DW$T$192, DW_AT_decl_file("D:\tools_dl\ti-cgt-c6000\ti-cgt-c6000_8.3.12\include\sys/_stdint.h")
	.dwattr $C$DW$T$192, DW_AT_decl_line(0x4b)
	.dwattr $C$DW$T$192, DW_AT_decl_column(0x15)

$C$DW$T$18	.dwtag  DW_TAG_base_type
	.dwattr $C$DW$T$18, DW_AT_encoding(DW_ATE_float)
	.dwattr $C$DW$T$18, DW_AT_name("float")
	.dwattr $C$DW$T$18, DW_AT_byte_size(0x04)

$C$DW$T$193	.dwtag  DW_TAG_typedef
	.dwattr $C$DW$T$193, DW_AT_name("__float_t")
	.dwattr $C$DW$T$193, DW_AT_type(*$C$DW$T$18)
	.dwattr $C$DW$T$193, DW_AT_language(DW_LANG_C)
	.dwattr $C$DW$T$193, DW_AT_decl_file("D:\tools_dl\ti-cgt-c6000\ti-cgt-c6000_8.3.12\include\machine/_types.h")
	.dwattr $C$DW$T$193, DW_AT_decl_line(0x70)
	.dwattr $C$DW$T$193, DW_AT_decl_column(0x10)

$C$DW$T$19	.dwtag  DW_TAG_base_type
	.dwattr $C$DW$T$19, DW_AT_encoding(DW_ATE_float)
	.dwattr $C$DW$T$19, DW_AT_name("double")
	.dwattr $C$DW$T$19, DW_AT_byte_size(0x08)

$C$DW$T$195	.dwtag  DW_TAG_typedef
	.dwattr $C$DW$T$195, DW_AT_name("__double_t")
	.dwattr $C$DW$T$195, DW_AT_type(*$C$DW$T$19)
	.dwattr $C$DW$T$195, DW_AT_language(DW_LANG_C)
	.dwattr $C$DW$T$195, DW_AT_decl_file("D:\tools_dl\ti-cgt-c6000\ti-cgt-c6000_8.3.12\include\machine/_types.h")
	.dwattr $C$DW$T$195, DW_AT_decl_line(0x6f)
	.dwattr $C$DW$T$195, DW_AT_decl_column(0x11)

$C$DW$T$20	.dwtag  DW_TAG_base_type
	.dwattr $C$DW$T$20, DW_AT_encoding(DW_ATE_float)
	.dwattr $C$DW$T$20, DW_AT_name("long double")
	.dwattr $C$DW$T$20, DW_AT_byte_size(0x08)

$C$DW$T$21	.dwtag  DW_TAG_base_type
	.dwattr $C$DW$T$21, DW_AT_encoding(DW_ATE_TI_complex_signed)
	.dwattr $C$DW$T$21, DW_AT_name("cchar")
	.dwattr $C$DW$T$21, DW_AT_byte_size(0x02)

$C$DW$T$22	.dwtag  DW_TAG_base_type
	.dwattr $C$DW$T$22, DW_AT_encoding(DW_ATE_TI_complex_signed)
	.dwattr $C$DW$T$22, DW_AT_name("cshort")
	.dwattr $C$DW$T$22, DW_AT_byte_size(0x04)

$C$DW$T$23	.dwtag  DW_TAG_base_type
	.dwattr $C$DW$T$23, DW_AT_encoding(DW_ATE_TI_complex_signed)
	.dwattr $C$DW$T$23, DW_AT_name("cint")
	.dwattr $C$DW$T$23, DW_AT_byte_size(0x08)

$C$DW$T$24	.dwtag  DW_TAG_base_type
	.dwattr $C$DW$T$24, DW_AT_encoding(DW_ATE_TI_complex_signed)
	.dwattr $C$DW$T$24, DW_AT_name("clonglong")
	.dwattr $C$DW$T$24, DW_AT_byte_size(0x10)

$C$DW$T$25	.dwtag  DW_TAG_base_type
	.dwattr $C$DW$T$25, DW_AT_encoding(DW_ATE_TI_complex_float)
	.dwattr $C$DW$T$25, DW_AT_name("cfloat")
	.dwattr $C$DW$T$25, DW_AT_byte_size(0x08)

$C$DW$T$26	.dwtag  DW_TAG_base_type
	.dwattr $C$DW$T$26, DW_AT_encoding(DW_ATE_TI_complex_float)
	.dwattr $C$DW$T$26, DW_AT_name("cdouble")
	.dwattr $C$DW$T$26, DW_AT_byte_size(0x10)

$C$DW$T$197	.dwtag  DW_TAG_pointer_type
	.dwattr $C$DW$T$197, DW_AT_type(*$C$DW$T$5)
	.dwattr $C$DW$T$197, DW_AT_address_class(0x20)

$C$DW$T$198	.dwtag  DW_TAG_typedef
	.dwattr $C$DW$T$198, DW_AT_name("__va_list")
	.dwattr $C$DW$T$198, DW_AT_type(*$C$DW$T$197)
	.dwattr $C$DW$T$198, DW_AT_language(DW_LANG_C)
	.dwattr $C$DW$T$198, DW_AT_decl_file("D:\tools_dl\ti-cgt-c6000\ti-cgt-c6000_8.3.12\include\machine/_types.h")
	.dwattr $C$DW$T$198, DW_AT_decl_line(0xaa)
	.dwattr $C$DW$T$198, DW_AT_decl_column(0x13)


$C$DW$T$27	.dwtag  DW_TAG_structure_type
	.dwattr $C$DW$T$27, DW_AT_name("__mq")
	.dwattr $C$DW$T$27, DW_AT_declaration
	.dwattr $C$DW$T$27, DW_AT_decl_file("D:\tools_dl\ti-cgt-c6000\ti-cgt-c6000_8.3.12\include\sys/_types.h")
	.dwattr $C$DW$T$27, DW_AT_decl_line(0x4c)
	.dwattr $C$DW$T$27, DW_AT_decl_column(0x10)
	.dwendtag $C$DW$T$27

$C$DW$T$199	.dwtag  DW_TAG_pointer_type
	.dwattr $C$DW$T$199, DW_AT_type(*$C$DW$T$27)
	.dwattr $C$DW$T$199, DW_AT_address_class(0x20)

$C$DW$T$200	.dwtag  DW_TAG_typedef
	.dwattr $C$DW$T$200, DW_AT_name("__mqd_t")
	.dwattr $C$DW$T$200, DW_AT_type(*$C$DW$T$199)
	.dwattr $C$DW$T$200, DW_AT_language(DW_LANG_C)
	.dwattr $C$DW$T$200, DW_AT_decl_file("D:\tools_dl\ti-cgt-c6000\ti-cgt-c6000_8.3.12\include\sys/_types.h")
	.dwattr $C$DW$T$200, DW_AT_decl_line(0x4c)
	.dwattr $C$DW$T$200, DW_AT_decl_column(0x16)


$C$DW$T$28	.dwtag  DW_TAG_structure_type
	.dwattr $C$DW$T$28, DW_AT_name("__timer")
	.dwattr $C$DW$T$28, DW_AT_declaration
	.dwattr $C$DW$T$28, DW_AT_decl_file("D:\tools_dl\ti-cgt-c6000\ti-cgt-c6000_8.3.12\include\sys/_types.h")
	.dwattr $C$DW$T$28, DW_AT_decl_line(0x4b)
	.dwattr $C$DW$T$28, DW_AT_decl_column(0x10)
	.dwendtag $C$DW$T$28

$C$DW$T$201	.dwtag  DW_TAG_pointer_type
	.dwattr $C$DW$T$201, DW_AT_type(*$C$DW$T$28)
	.dwattr $C$DW$T$201, DW_AT_address_class(0x20)

$C$DW$T$202	.dwtag  DW_TAG_typedef
	.dwattr $C$DW$T$202, DW_AT_name("__timer_t")
	.dwattr $C$DW$T$202, DW_AT_type(*$C$DW$T$201)
	.dwattr $C$DW$T$202, DW_AT_language(DW_LANG_C)
	.dwattr $C$DW$T$202, DW_AT_decl_file("D:\tools_dl\ti-cgt-c6000\ti-cgt-c6000_8.3.12\include\sys/_types.h")
	.dwattr $C$DW$T$202, DW_AT_decl_line(0x4b)
	.dwattr $C$DW$T$202, DW_AT_decl_column(0x19)

	.dwattr $C$DW$CU, DW_AT_language(DW_LANG_C)

;***************************************************************
;* DWARF CIE ENTRIES                                           *
;***************************************************************

$C$DW$CIE	.dwcie 19
	.dwcfi	cfa_register, 31
	.dwcfi	cfa_offset, 0
	.dwcfi	same_value, 10
	.dwcfi	same_value, 11
	.dwcfi	same_value, 12
	.dwcfi	same_value, 13
	.dwcfi	same_value, 14
	.dwcfi	same_value, 15
	.dwcfi	same_value, 26
	.dwcfi	same_value, 27
	.dwcfi	same_value, 28
	.dwcfi	same_value, 29
	.dwcfi	same_value, 30
	.dwcfi	same_value, 31
	.dwendentry

;***************************************************************
;* DWARF REGISTER MAP                                          *
;***************************************************************

$C$DW$96	.dwtag  DW_TAG_TI_assign_register
	.dwattr $C$DW$96, DW_AT_name("A0")
	.dwattr $C$DW$96, DW_AT_location[DW_OP_reg0]

$C$DW$97	.dwtag  DW_TAG_TI_assign_register
	.dwattr $C$DW$97, DW_AT_name("A1")
	.dwattr $C$DW$97, DW_AT_location[DW_OP_reg1]

$C$DW$98	.dwtag  DW_TAG_TI_assign_register
	.dwattr $C$DW$98, DW_AT_name("A2")
	.dwattr $C$DW$98, DW_AT_location[DW_OP_reg2]

$C$DW$99	.dwtag  DW_TAG_TI_assign_register
	.dwattr $C$DW$99, DW_AT_name("A3")
	.dwattr $C$DW$99, DW_AT_location[DW_OP_reg3]

$C$DW$100	.dwtag  DW_TAG_TI_assign_register
	.dwattr $C$DW$100, DW_AT_name("A4")
	.dwattr $C$DW$100, DW_AT_location[DW_OP_reg4]

$C$DW$101	.dwtag  DW_TAG_TI_assign_register
	.dwattr $C$DW$101, DW_AT_name("A5")
	.dwattr $C$DW$101, DW_AT_location[DW_OP_reg5]

$C$DW$102	.dwtag  DW_TAG_TI_assign_register
	.dwattr $C$DW$102, DW_AT_name("A6")
	.dwattr $C$DW$102, DW_AT_location[DW_OP_reg6]

$C$DW$103	.dwtag  DW_TAG_TI_assign_register
	.dwattr $C$DW$103, DW_AT_name("A7")
	.dwattr $C$DW$103, DW_AT_location[DW_OP_reg7]

$C$DW$104	.dwtag  DW_TAG_TI_assign_register
	.dwattr $C$DW$104, DW_AT_name("A8")
	.dwattr $C$DW$104, DW_AT_location[DW_OP_reg8]

$C$DW$105	.dwtag  DW_TAG_TI_assign_register
	.dwattr $C$DW$105, DW_AT_name("A9")
	.dwattr $C$DW$105, DW_AT_location[DW_OP_reg9]

$C$DW$106	.dwtag  DW_TAG_TI_assign_register
	.dwattr $C$DW$106, DW_AT_name("A10")
	.dwattr $C$DW$106, DW_AT_location[DW_OP_reg10]

$C$DW$107	.dwtag  DW_TAG_TI_assign_register
	.dwattr $C$DW$107, DW_AT_name("A11")
	.dwattr $C$DW$107, DW_AT_location[DW_OP_reg11]

$C$DW$108	.dwtag  DW_TAG_TI_assign_register
	.dwattr $C$DW$108, DW_AT_name("A12")
	.dwattr $C$DW$108, DW_AT_location[DW_OP_reg12]

$C$DW$109	.dwtag  DW_TAG_TI_assign_register
	.dwattr $C$DW$109, DW_AT_name("A13")
	.dwattr $C$DW$109, DW_AT_location[DW_OP_reg13]

$C$DW$110	.dwtag  DW_TAG_TI_assign_register
	.dwattr $C$DW$110, DW_AT_name("A14")
	.dwattr $C$DW$110, DW_AT_location[DW_OP_reg14]

$C$DW$111	.dwtag  DW_TAG_TI_assign_register
	.dwattr $C$DW$111, DW_AT_name("A15")
	.dwattr $C$DW$111, DW_AT_location[DW_OP_reg15]

$C$DW$112	.dwtag  DW_TAG_TI_assign_register
	.dwattr $C$DW$112, DW_AT_name("FP")
	.dwattr $C$DW$112, DW_AT_location[DW_OP_regx 0x20]

$C$DW$113	.dwtag  DW_TAG_TI_assign_register
	.dwattr $C$DW$113, DW_AT_name("A16")
	.dwattr $C$DW$113, DW_AT_location[DW_OP_regx 0x25]

$C$DW$114	.dwtag  DW_TAG_TI_assign_register
	.dwattr $C$DW$114, DW_AT_name("A17")
	.dwattr $C$DW$114, DW_AT_location[DW_OP_regx 0x26]

$C$DW$115	.dwtag  DW_TAG_TI_assign_register
	.dwattr $C$DW$115, DW_AT_name("A18")
	.dwattr $C$DW$115, DW_AT_location[DW_OP_regx 0x27]

$C$DW$116	.dwtag  DW_TAG_TI_assign_register
	.dwattr $C$DW$116, DW_AT_name("A19")
	.dwattr $C$DW$116, DW_AT_location[DW_OP_regx 0x28]

$C$DW$117	.dwtag  DW_TAG_TI_assign_register
	.dwattr $C$DW$117, DW_AT_name("A20")
	.dwattr $C$DW$117, DW_AT_location[DW_OP_regx 0x29]

$C$DW$118	.dwtag  DW_TAG_TI_assign_register
	.dwattr $C$DW$118, DW_AT_name("A21")
	.dwattr $C$DW$118, DW_AT_location[DW_OP_regx 0x2a]

$C$DW$119	.dwtag  DW_TAG_TI_assign_register
	.dwattr $C$DW$119, DW_AT_name("A22")
	.dwattr $C$DW$119, DW_AT_location[DW_OP_regx 0x2b]

$C$DW$120	.dwtag  DW_TAG_TI_assign_register
	.dwattr $C$DW$120, DW_AT_name("A23")
	.dwattr $C$DW$120, DW_AT_location[DW_OP_regx 0x2c]

$C$DW$121	.dwtag  DW_TAG_TI_assign_register
	.dwattr $C$DW$121, DW_AT_name("A24")
	.dwattr $C$DW$121, DW_AT_location[DW_OP_regx 0x2d]

$C$DW$122	.dwtag  DW_TAG_TI_assign_register
	.dwattr $C$DW$122, DW_AT_name("A25")
	.dwattr $C$DW$122, DW_AT_location[DW_OP_regx 0x2e]

$C$DW$123	.dwtag  DW_TAG_TI_assign_register
	.dwattr $C$DW$123, DW_AT_name("A26")
	.dwattr $C$DW$123, DW_AT_location[DW_OP_regx 0x2f]

$C$DW$124	.dwtag  DW_TAG_TI_assign_register
	.dwattr $C$DW$124, DW_AT_name("A27")
	.dwattr $C$DW$124, DW_AT_location[DW_OP_regx 0x30]

$C$DW$125	.dwtag  DW_TAG_TI_assign_register
	.dwattr $C$DW$125, DW_AT_name("A28")
	.dwattr $C$DW$125, DW_AT_location[DW_OP_regx 0x31]

$C$DW$126	.dwtag  DW_TAG_TI_assign_register
	.dwattr $C$DW$126, DW_AT_name("A29")
	.dwattr $C$DW$126, DW_AT_location[DW_OP_regx 0x32]

$C$DW$127	.dwtag  DW_TAG_TI_assign_register
	.dwattr $C$DW$127, DW_AT_name("A30")
	.dwattr $C$DW$127, DW_AT_location[DW_OP_regx 0x33]

$C$DW$128	.dwtag  DW_TAG_TI_assign_register
	.dwattr $C$DW$128, DW_AT_name("A31")
	.dwattr $C$DW$128, DW_AT_location[DW_OP_regx 0x34]

$C$DW$129	.dwtag  DW_TAG_TI_assign_register
	.dwattr $C$DW$129, DW_AT_name("B0")
	.dwattr $C$DW$129, DW_AT_location[DW_OP_reg16]

$C$DW$130	.dwtag  DW_TAG_TI_assign_register
	.dwattr $C$DW$130, DW_AT_name("B1")
	.dwattr $C$DW$130, DW_AT_location[DW_OP_reg17]

$C$DW$131	.dwtag  DW_TAG_TI_assign_register
	.dwattr $C$DW$131, DW_AT_name("B2")
	.dwattr $C$DW$131, DW_AT_location[DW_OP_reg18]

$C$DW$132	.dwtag  DW_TAG_TI_assign_register
	.dwattr $C$DW$132, DW_AT_name("B3")
	.dwattr $C$DW$132, DW_AT_location[DW_OP_reg19]

$C$DW$133	.dwtag  DW_TAG_TI_assign_register
	.dwattr $C$DW$133, DW_AT_name("B4")
	.dwattr $C$DW$133, DW_AT_location[DW_OP_reg20]

$C$DW$134	.dwtag  DW_TAG_TI_assign_register
	.dwattr $C$DW$134, DW_AT_name("B5")
	.dwattr $C$DW$134, DW_AT_location[DW_OP_reg21]

$C$DW$135	.dwtag  DW_TAG_TI_assign_register
	.dwattr $C$DW$135, DW_AT_name("B6")
	.dwattr $C$DW$135, DW_AT_location[DW_OP_reg22]

$C$DW$136	.dwtag  DW_TAG_TI_assign_register
	.dwattr $C$DW$136, DW_AT_name("B7")
	.dwattr $C$DW$136, DW_AT_location[DW_OP_reg23]

$C$DW$137	.dwtag  DW_TAG_TI_assign_register
	.dwattr $C$DW$137, DW_AT_name("B8")
	.dwattr $C$DW$137, DW_AT_location[DW_OP_reg24]

$C$DW$138	.dwtag  DW_TAG_TI_assign_register
	.dwattr $C$DW$138, DW_AT_name("B9")
	.dwattr $C$DW$138, DW_AT_location[DW_OP_reg25]

$C$DW$139	.dwtag  DW_TAG_TI_assign_register
	.dwattr $C$DW$139, DW_AT_name("B10")
	.dwattr $C$DW$139, DW_AT_location[DW_OP_reg26]

$C$DW$140	.dwtag  DW_TAG_TI_assign_register
	.dwattr $C$DW$140, DW_AT_name("B11")
	.dwattr $C$DW$140, DW_AT_location[DW_OP_reg27]

$C$DW$141	.dwtag  DW_TAG_TI_assign_register
	.dwattr $C$DW$141, DW_AT_name("B12")
	.dwattr $C$DW$141, DW_AT_location[DW_OP_reg28]

$C$DW$142	.dwtag  DW_TAG_TI_assign_register
	.dwattr $C$DW$142, DW_AT_name("B13")
	.dwattr $C$DW$142, DW_AT_location[DW_OP_reg29]

$C$DW$143	.dwtag  DW_TAG_TI_assign_register
	.dwattr $C$DW$143, DW_AT_name("DP")
	.dwattr $C$DW$143, DW_AT_location[DW_OP_reg30]

$C$DW$144	.dwtag  DW_TAG_TI_assign_register
	.dwattr $C$DW$144, DW_AT_name("SP")
	.dwattr $C$DW$144, DW_AT_location[DW_OP_reg31]

$C$DW$145	.dwtag  DW_TAG_TI_assign_register
	.dwattr $C$DW$145, DW_AT_name("B16")
	.dwattr $C$DW$145, DW_AT_location[DW_OP_regx 0x35]

$C$DW$146	.dwtag  DW_TAG_TI_assign_register
	.dwattr $C$DW$146, DW_AT_name("B17")
	.dwattr $C$DW$146, DW_AT_location[DW_OP_regx 0x36]

$C$DW$147	.dwtag  DW_TAG_TI_assign_register
	.dwattr $C$DW$147, DW_AT_name("B18")
	.dwattr $C$DW$147, DW_AT_location[DW_OP_regx 0x37]

$C$DW$148	.dwtag  DW_TAG_TI_assign_register
	.dwattr $C$DW$148, DW_AT_name("B19")
	.dwattr $C$DW$148, DW_AT_location[DW_OP_regx 0x38]

$C$DW$149	.dwtag  DW_TAG_TI_assign_register
	.dwattr $C$DW$149, DW_AT_name("B20")
	.dwattr $C$DW$149, DW_AT_location[DW_OP_regx 0x39]

$C$DW$150	.dwtag  DW_TAG_TI_assign_register
	.dwattr $C$DW$150, DW_AT_name("B21")
	.dwattr $C$DW$150, DW_AT_location[DW_OP_regx 0x3a]

$C$DW$151	.dwtag  DW_TAG_TI_assign_register
	.dwattr $C$DW$151, DW_AT_name("B22")
	.dwattr $C$DW$151, DW_AT_location[DW_OP_regx 0x3b]

$C$DW$152	.dwtag  DW_TAG_TI_assign_register
	.dwattr $C$DW$152, DW_AT_name("B23")
	.dwattr $C$DW$152, DW_AT_location[DW_OP_regx 0x3c]

$C$DW$153	.dwtag  DW_TAG_TI_assign_register
	.dwattr $C$DW$153, DW_AT_name("B24")
	.dwattr $C$DW$153, DW_AT_location[DW_OP_regx 0x3d]

$C$DW$154	.dwtag  DW_TAG_TI_assign_register
	.dwattr $C$DW$154, DW_AT_name("B25")
	.dwattr $C$DW$154, DW_AT_location[DW_OP_regx 0x3e]

$C$DW$155	.dwtag  DW_TAG_TI_assign_register
	.dwattr $C$DW$155, DW_AT_name("B26")
	.dwattr $C$DW$155, DW_AT_location[DW_OP_regx 0x3f]

$C$DW$156	.dwtag  DW_TAG_TI_assign_register
	.dwattr $C$DW$156, DW_AT_name("B27")
	.dwattr $C$DW$156, DW_AT_location[DW_OP_regx 0x40]

$C$DW$157	.dwtag  DW_TAG_TI_assign_register
	.dwattr $C$DW$157, DW_AT_name("B28")
	.dwattr $C$DW$157, DW_AT_location[DW_OP_regx 0x41]

$C$DW$158	.dwtag  DW_TAG_TI_assign_register
	.dwattr $C$DW$158, DW_AT_name("B29")
	.dwattr $C$DW$158, DW_AT_location[DW_OP_regx 0x42]

$C$DW$159	.dwtag  DW_TAG_TI_assign_register
	.dwattr $C$DW$159, DW_AT_name("B30")
	.dwattr $C$DW$159, DW_AT_location[DW_OP_regx 0x43]

$C$DW$160	.dwtag  DW_TAG_TI_assign_register
	.dwattr $C$DW$160, DW_AT_name("B31")
	.dwattr $C$DW$160, DW_AT_location[DW_OP_regx 0x44]

$C$DW$161	.dwtag  DW_TAG_TI_assign_register
	.dwattr $C$DW$161, DW_AT_name("PC")
	.dwattr $C$DW$161, DW_AT_location[DW_OP_regx 0x21]

$C$DW$162	.dwtag  DW_TAG_TI_assign_register
	.dwattr $C$DW$162, DW_AT_name("PCE1")
	.dwattr $C$DW$162, DW_AT_location[DW_OP_regx 0x21]

$C$DW$163	.dwtag  DW_TAG_TI_assign_register
	.dwattr $C$DW$163, DW_AT_name("IRP")
	.dwattr $C$DW$163, DW_AT_location[DW_OP_regx 0x22]

$C$DW$164	.dwtag  DW_TAG_TI_assign_register
	.dwattr $C$DW$164, DW_AT_name("IFR")
	.dwattr $C$DW$164, DW_AT_location[DW_OP_regx 0x23]

$C$DW$165	.dwtag  DW_TAG_TI_assign_register
	.dwattr $C$DW$165, DW_AT_name("NRP")
	.dwattr $C$DW$165, DW_AT_location[DW_OP_regx 0x24]

$C$DW$166	.dwtag  DW_TAG_TI_assign_register
	.dwattr $C$DW$166, DW_AT_name("CSR")
	.dwattr $C$DW$166, DW_AT_location[DW_OP_regx 0x46]

$C$DW$167	.dwtag  DW_TAG_TI_assign_register
	.dwattr $C$DW$167, DW_AT_name("CSR")
	.dwattr $C$DW$167, DW_AT_location[DW_OP_regx 0x46]

$C$DW$168	.dwtag  DW_TAG_TI_assign_register
	.dwattr $C$DW$168, DW_AT_name("SSR")
	.dwattr $C$DW$168, DW_AT_location[DW_OP_regx 0x5b]

$C$DW$169	.dwtag  DW_TAG_TI_assign_register
	.dwattr $C$DW$169, DW_AT_name("CSR")
	.dwattr $C$DW$169, DW_AT_location[DW_OP_regx 0x46]

$C$DW$170	.dwtag  DW_TAG_TI_assign_register
	.dwattr $C$DW$170, DW_AT_name("AMR")
	.dwattr $C$DW$170, DW_AT_location[DW_OP_regx 0x45]

$C$DW$171	.dwtag  DW_TAG_TI_assign_register
	.dwattr $C$DW$171, DW_AT_name("ISR")
	.dwattr $C$DW$171, DW_AT_location[DW_OP_regx 0x47]

$C$DW$172	.dwtag  DW_TAG_TI_assign_register
	.dwattr $C$DW$172, DW_AT_name("ICR")
	.dwattr $C$DW$172, DW_AT_location[DW_OP_regx 0x48]

$C$DW$173	.dwtag  DW_TAG_TI_assign_register
	.dwattr $C$DW$173, DW_AT_name("IER")
	.dwattr $C$DW$173, DW_AT_location[DW_OP_regx 0x49]

$C$DW$174	.dwtag  DW_TAG_TI_assign_register
	.dwattr $C$DW$174, DW_AT_name("ISTP")
	.dwattr $C$DW$174, DW_AT_location[DW_OP_regx 0x4a]

$C$DW$175	.dwtag  DW_TAG_TI_assign_register
	.dwattr $C$DW$175, DW_AT_name("IN")
	.dwattr $C$DW$175, DW_AT_location[DW_OP_regx 0x4b]

$C$DW$176	.dwtag  DW_TAG_TI_assign_register
	.dwattr $C$DW$176, DW_AT_name("OUT")
	.dwattr $C$DW$176, DW_AT_location[DW_OP_regx 0x4c]

$C$DW$177	.dwtag  DW_TAG_TI_assign_register
	.dwattr $C$DW$177, DW_AT_name("ACR")
	.dwattr $C$DW$177, DW_AT_location[DW_OP_regx 0x4d]

$C$DW$178	.dwtag  DW_TAG_TI_assign_register
	.dwattr $C$DW$178, DW_AT_name("ADR")
	.dwattr $C$DW$178, DW_AT_location[DW_OP_regx 0x4e]

$C$DW$179	.dwtag  DW_TAG_TI_assign_register
	.dwattr $C$DW$179, DW_AT_name("GFPGFR")
	.dwattr $C$DW$179, DW_AT_location[DW_OP_regx 0x52]

$C$DW$180	.dwtag  DW_TAG_TI_assign_register
	.dwattr $C$DW$180, DW_AT_name("DIER")
	.dwattr $C$DW$180, DW_AT_location[DW_OP_regx 0x53]

$C$DW$181	.dwtag  DW_TAG_TI_assign_register
	.dwattr $C$DW$181, DW_AT_name("REP")
	.dwattr $C$DW$181, DW_AT_location[DW_OP_regx 0x54]

$C$DW$182	.dwtag  DW_TAG_TI_assign_register
	.dwattr $C$DW$182, DW_AT_name("TSCL")
	.dwattr $C$DW$182, DW_AT_location[DW_OP_regx 0x55]

$C$DW$183	.dwtag  DW_TAG_TI_assign_register
	.dwattr $C$DW$183, DW_AT_name("TSCH")
	.dwattr $C$DW$183, DW_AT_location[DW_OP_regx 0x56]

$C$DW$184	.dwtag  DW_TAG_TI_assign_register
	.dwattr $C$DW$184, DW_AT_name("ARP")
	.dwattr $C$DW$184, DW_AT_location[DW_OP_regx 0x57]

$C$DW$185	.dwtag  DW_TAG_TI_assign_register
	.dwattr $C$DW$185, DW_AT_name("ILC")
	.dwattr $C$DW$185, DW_AT_location[DW_OP_regx 0x58]

$C$DW$186	.dwtag  DW_TAG_TI_assign_register
	.dwattr $C$DW$186, DW_AT_name("RILC")
	.dwattr $C$DW$186, DW_AT_location[DW_OP_regx 0x59]

$C$DW$187	.dwtag  DW_TAG_TI_assign_register
	.dwattr $C$DW$187, DW_AT_name("DNUM")
	.dwattr $C$DW$187, DW_AT_location[DW_OP_regx 0x5a]

$C$DW$188	.dwtag  DW_TAG_TI_assign_register
	.dwattr $C$DW$188, DW_AT_name("GPLYA")
	.dwattr $C$DW$188, DW_AT_location[DW_OP_regx 0x5c]

$C$DW$189	.dwtag  DW_TAG_TI_assign_register
	.dwattr $C$DW$189, DW_AT_name("GPLYB")
	.dwattr $C$DW$189, DW_AT_location[DW_OP_regx 0x5d]

$C$DW$190	.dwtag  DW_TAG_TI_assign_register
	.dwattr $C$DW$190, DW_AT_name("TSR")
	.dwattr $C$DW$190, DW_AT_location[DW_OP_regx 0x5e]

$C$DW$191	.dwtag  DW_TAG_TI_assign_register
	.dwattr $C$DW$191, DW_AT_name("ITSR")
	.dwattr $C$DW$191, DW_AT_location[DW_OP_regx 0x5f]

$C$DW$192	.dwtag  DW_TAG_TI_assign_register
	.dwattr $C$DW$192, DW_AT_name("NTSR")
	.dwattr $C$DW$192, DW_AT_location[DW_OP_regx 0x60]

$C$DW$193	.dwtag  DW_TAG_TI_assign_register
	.dwattr $C$DW$193, DW_AT_name("EFR")
	.dwattr $C$DW$193, DW_AT_location[DW_OP_regx 0x61]

$C$DW$194	.dwtag  DW_TAG_TI_assign_register
	.dwattr $C$DW$194, DW_AT_name("ECR")
	.dwattr $C$DW$194, DW_AT_location[DW_OP_regx 0x62]

$C$DW$195	.dwtag  DW_TAG_TI_assign_register
	.dwattr $C$DW$195, DW_AT_name("IERR")
	.dwattr $C$DW$195, DW_AT_location[DW_OP_regx 0x63]

$C$DW$196	.dwtag  DW_TAG_TI_assign_register
	.dwattr $C$DW$196, DW_AT_name("DMSG")
	.dwattr $C$DW$196, DW_AT_location[DW_OP_regx 0x64]

$C$DW$197	.dwtag  DW_TAG_TI_assign_register
	.dwattr $C$DW$197, DW_AT_name("CMSG")
	.dwattr $C$DW$197, DW_AT_location[DW_OP_regx 0x65]

$C$DW$198	.dwtag  DW_TAG_TI_assign_register
	.dwattr $C$DW$198, DW_AT_name("DT_DMA_ADDR")
	.dwattr $C$DW$198, DW_AT_location[DW_OP_regx 0x66]

$C$DW$199	.dwtag  DW_TAG_TI_assign_register
	.dwattr $C$DW$199, DW_AT_name("DT_DMA_DATA")
	.dwattr $C$DW$199, DW_AT_location[DW_OP_regx 0x67]

$C$DW$200	.dwtag  DW_TAG_TI_assign_register
	.dwattr $C$DW$200, DW_AT_name("DT_DMA_CNTL")
	.dwattr $C$DW$200, DW_AT_location[DW_OP_regx 0x68]

$C$DW$201	.dwtag  DW_TAG_TI_assign_register
	.dwattr $C$DW$201, DW_AT_name("TCU_CNTL")
	.dwattr $C$DW$201, DW_AT_location[DW_OP_regx 0x69]

$C$DW$202	.dwtag  DW_TAG_TI_assign_register
	.dwattr $C$DW$202, DW_AT_name("RTDX_REC_CNTL")
	.dwattr $C$DW$202, DW_AT_location[DW_OP_regx 0x6a]

$C$DW$203	.dwtag  DW_TAG_TI_assign_register
	.dwattr $C$DW$203, DW_AT_name("RTDX_XMT_CNTL")
	.dwattr $C$DW$203, DW_AT_location[DW_OP_regx 0x6b]

$C$DW$204	.dwtag  DW_TAG_TI_assign_register
	.dwattr $C$DW$204, DW_AT_name("RTDX_CFG")
	.dwattr $C$DW$204, DW_AT_location[DW_OP_regx 0x6c]

$C$DW$205	.dwtag  DW_TAG_TI_assign_register
	.dwattr $C$DW$205, DW_AT_name("RTDX_RDATA")
	.dwattr $C$DW$205, DW_AT_location[DW_OP_regx 0x6d]

$C$DW$206	.dwtag  DW_TAG_TI_assign_register
	.dwattr $C$DW$206, DW_AT_name("RTDX_WDATA")
	.dwattr $C$DW$206, DW_AT_location[DW_OP_regx 0x6e]

$C$DW$207	.dwtag  DW_TAG_TI_assign_register
	.dwattr $C$DW$207, DW_AT_name("RTDX_RADDR")
	.dwattr $C$DW$207, DW_AT_location[DW_OP_regx 0x6f]

$C$DW$208	.dwtag  DW_TAG_TI_assign_register
	.dwattr $C$DW$208, DW_AT_name("RTDX_WADDR")
	.dwattr $C$DW$208, DW_AT_location[DW_OP_regx 0x70]

$C$DW$209	.dwtag  DW_TAG_TI_assign_register
	.dwattr $C$DW$209, DW_AT_name("MFREG0")
	.dwattr $C$DW$209, DW_AT_location[DW_OP_regx 0x71]

$C$DW$210	.dwtag  DW_TAG_TI_assign_register
	.dwattr $C$DW$210, DW_AT_name("DBG_STAT")
	.dwattr $C$DW$210, DW_AT_location[DW_OP_regx 0x72]

$C$DW$211	.dwtag  DW_TAG_TI_assign_register
	.dwattr $C$DW$211, DW_AT_name("BRK_EN")
	.dwattr $C$DW$211, DW_AT_location[DW_OP_regx 0x73]

$C$DW$212	.dwtag  DW_TAG_TI_assign_register
	.dwattr $C$DW$212, DW_AT_name("HWBP0_CNT")
	.dwattr $C$DW$212, DW_AT_location[DW_OP_regx 0x74]

$C$DW$213	.dwtag  DW_TAG_TI_assign_register
	.dwattr $C$DW$213, DW_AT_name("HWBP0")
	.dwattr $C$DW$213, DW_AT_location[DW_OP_regx 0x75]

$C$DW$214	.dwtag  DW_TAG_TI_assign_register
	.dwattr $C$DW$214, DW_AT_name("HWBP1")
	.dwattr $C$DW$214, DW_AT_location[DW_OP_regx 0x76]

$C$DW$215	.dwtag  DW_TAG_TI_assign_register
	.dwattr $C$DW$215, DW_AT_name("HWBP2")
	.dwattr $C$DW$215, DW_AT_location[DW_OP_regx 0x77]

$C$DW$216	.dwtag  DW_TAG_TI_assign_register
	.dwattr $C$DW$216, DW_AT_name("HWBP3")
	.dwattr $C$DW$216, DW_AT_location[DW_OP_regx 0x78]

$C$DW$217	.dwtag  DW_TAG_TI_assign_register
	.dwattr $C$DW$217, DW_AT_name("OVERLAY")
	.dwattr $C$DW$217, DW_AT_location[DW_OP_regx 0x79]

$C$DW$218	.dwtag  DW_TAG_TI_assign_register
	.dwattr $C$DW$218, DW_AT_name("PC_PROF")
	.dwattr $C$DW$218, DW_AT_location[DW_OP_regx 0x7a]

$C$DW$219	.dwtag  DW_TAG_TI_assign_register
	.dwattr $C$DW$219, DW_AT_name("ATSR")
	.dwattr $C$DW$219, DW_AT_location[DW_OP_regx 0x7b]

$C$DW$220	.dwtag  DW_TAG_TI_assign_register
	.dwattr $C$DW$220, DW_AT_name("TRR")
	.dwattr $C$DW$220, DW_AT_location[DW_OP_regx 0x7c]

$C$DW$221	.dwtag  DW_TAG_TI_assign_register
	.dwattr $C$DW$221, DW_AT_name("TCRR")
	.dwattr $C$DW$221, DW_AT_location[DW_OP_regx 0x7d]

	.dwendtag $C$DW$CU

