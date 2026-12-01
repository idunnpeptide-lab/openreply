import { NextRequest, NextResponse } from "next/server";
import {
  TrendWatchNotConfiguredError,
  TrendWatchServiceError,
  trendWatchRequest,
} from "@/lib/trend-watch/server";
import { getCurrentWorkspaceContext } from "@/lib/workspace-access";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

const LIMIT = 50 * 1024 * 1024;
const EXTENSION = /\.(mp4|mov|m4v|webm|mkv|mp3|m4a|wav|aac)$/i;

export async function POST(request: NextRequest) {
  const workspace = await getCurrentWorkspaceContext();
  if (!workspace) return NextResponse.json({ success: false, error: "Unauthorized" }, { status: 401 });
  const stated = Number(request.headers.get("content-length") || "0");
  if (stated > LIMIT + 128 * 1024) {
    return NextResponse.json({ success: false, error: "Upload limit is 50 MiB" }, { status: 413 });
  }
  try {
    const form = await request.formData();
    const file = form.get("file");
    if (!(file instanceof File) || file.size < 1 || file.size > LIMIT || !EXTENSION.test(file.name)) {
      return NextResponse.json({
        success: false,
        error: "Choose an MP4, MOV, WEBM, MKV or supported audio file under 50 MiB; try a shorter or supported file.",
      }, { status: 422 });
    }
    const safeForm = new FormData();
    // Do not leak original filenames or reject Ukrainian/other Unicode filenames.
    const extension = file.name.match(EXTENSION)?.[1]?.toLowerCase();
    const safeFilename = "upload_" + crypto.randomUUID().replace(/-/g, "") + "." + extension;
    safeForm.append("file", file, safeFilename);
    const data = await trendWatchRequest<unknown>(
      workspace.workspaceId,
      "/v1/transcriptions/upload",
      { method: "POST", body: safeForm, signal: AbortSignal.timeout(240000) }
    );
    return NextResponse.json({ success: true, data }, { headers: { "Cache-Control": "no-store" } });
  } catch (error) {
    if (error instanceof TrendWatchNotConfiguredError) {
      return NextResponse.json({ success: false, error: error.message }, { status: 503 });
    }
    if (error instanceof TrendWatchServiceError) {
      return NextResponse.json({ success: false, error: error.message }, { status: error.status });
    }
    return NextResponse.json({
      success: false,
      error: "Video upload failed. Verify the file and try again.",
    }, { status: 502 });
  }
}
