from pathlib import Path
from openai import OpenAI
import os
import json
import csv
import glob

# 直接硬编码API密钥
API_KEY =
if not API_KEY:
    raise ValueError("API_KEY not provided")

# 输入文件夹路径（包含PDF文件）
INPUT_DIR = r""

# 输出根文件夹路径
OUTPUT_ROOT = "extracted_results"

print("=== 开始提取PDF内容 ===")

# 创建输出根文件夹
if not os.path.exists(OUTPUT_ROOT):
    os.makedirs(OUTPUT_ROOT)
    print(f"创建输出根文件夹: {OUTPUT_ROOT}")

# 获取所有PDF文件
pdf_files = glob.glob(os.path.join(INPUT_DIR, "*.pdf"))
print(f"找到 {len(pdf_files)} 个PDF文件")

# 遍历处理每个PDF文件
for pdf_file in pdf_files:
    print(f"\n=== 处理文件: {os.path.basename(pdf_file)} ===")
    
    # 获取PDF文件名（不含扩展名）
    pdf_name = os.path.splitext(os.path.basename(pdf_file))[0]
    
    # 为每个PDF文件创建独立的输出文件夹
    pdf_output_dir = os.path.join(OUTPUT_ROOT, pdf_name)
    
    # 输出文件夹路径
    SUMMARY_DIR = os.path.join(pdf_output_dir, "summary")
    TABLES_DIR = os.path.join(pdf_output_dir, "tables")
    IMAGES_DIR = os.path.join(pdf_output_dir, "images")
    
    # 输出文件路径
    SUMMARY_OUTPUT = os.path.join(SUMMARY_DIR, "article_summary.txt")
    TABLES_JSON_OUTPUT = os.path.join(TABLES_DIR, "api_extracted_tables.json")
    TABLES_CSV_OUTPUT = os.path.join(TABLES_DIR, "converted_tables")
    IMAGES_INFO_OUTPUT = os.path.join(IMAGES_DIR, "extracted_images.json")
    
    # 创建输出文件夹
    print("创建输出文件夹...")
    for directory in [pdf_output_dir, SUMMARY_DIR, TABLES_DIR, IMAGES_DIR, TABLES_CSV_OUTPUT]:
        if not os.path.exists(directory):
            os.makedirs(directory)
            print(f"创建文件夹: {directory}")
    
    # 1. 使用Moonshot API提取表格和文章摘要
    print("\n1. 使用Moonshot API提取表格和文章摘要...")
    
    try:
        client = OpenAI(
            api_key=API_KEY,
            base_url="https://api.moonshot.cn/v1",
        )
        
        print("上传PDF文件...")
        file_object = client.files.create(file=Path(pdf_file), purpose="file-extract")
        print(f"文件上传成功，文件ID: {file_object.id}")
        
        print("获取文件内容...")
        file_content = client.files.content(file_id=file_object.id).text
        print(f"文件内容获取成功，内容长度: {len(file_content)} 字符")
        
        # 构建请求，要求提取表格和文章摘要
        messages = [
            {
                "role": "system",
                "content": "你是 Kimi，由 Moonshot AI 提供的人工智能助手，你更擅长中文和英文的对话。你会为用户提供安全，有帮助，准确的回答。同时，你会拒绝一切涉及恐怖主义，种族歧视，黄色暴力等问题的回答。Moonshot AI 为专有名词，不可翻译成其他语言。",
            },
            {
                "role": "system",
                "content": file_content,
            },
            {
                "role": "user",
                "content": "请完成以下任务：\n1. 提取PDF文档中的所有表格，以JSON格式返回，包含表格内容、所在页码和表格标题，\n2. 生成PDF文档的详细摘要，包括研究背景、方法、结果和结论，并且，你是有机光伏领域的专家，在摘要后附所有有机光伏及其对应的能量转化效率，开路电压，短路电流，填充因子，电子，空穴迁移率，形貌参数，相曲尺寸，相区纯度，结晶性，结晶去向的相关数据及其影响因素的全部信息，并以表格的形式呈现。\n\n请按照以下格式返回结果：\n=== 表格 ===\n[JSON格式的表格数据]\n=== 摘要 ===\n[详细摘要内容]"
            },
        ]
        
        print("调用API提取表格和摘要...")
        completion = client.chat.completions.create(
            model="kimi-k2-turbo-preview",
            messages=messages,
            temperature=0.6,
            max_tokens=10000
        )
        
        response = completion.choices[0].message.content
        print("API调用成功")
        
        # 解析API响应
        print("解析API响应...")
        if "=== 表格 ===" in response and "=== 摘要 ===" in response:
            # 提取表格部分
            tables_part = response.split("=== 表格 ===")[1].split("=== 摘要 ===")[0].strip()
            # 提取摘要部分
            summary_part = response.split("=== 摘要 ===")[1].strip()
            
            # 保存表格数据
            try:
                tables_data = json.loads(tables_part)
                with open(TABLES_JSON_OUTPUT, "w", encoding="utf-8") as f:
                    json.dump(tables_data, f, ensure_ascii=False, indent=2)
                print(f"表格数据已保存到: {TABLES_JSON_OUTPUT}")
            except json.JSONDecodeError:
                print("警告：表格数据解析失败，将保存原始响应")
                with open(TABLES_JSON_OUTPUT, "w", encoding="utf-8") as f:
                    f.write(tables_part)
            
            # 保存摘要
            with open(SUMMARY_OUTPUT, "w", encoding="utf-8") as f:
                f.write(summary_part)
            print(f"文章摘要已保存到: {SUMMARY_OUTPUT}")
        else:
            print("警告：API响应格式不符合预期")
            # 保存原始响应
            with open(os.path.join(TABLES_DIR, "api_response.txt"), "w", encoding="utf-8") as f:
                f.write(response)
            print("原始响应已保存到: api_response.txt")
            
    except Exception as e:
        print(f"API提取过程中出错: {e}")
        import traceback
        traceback.print_exc()
    
    # 2. 使用本地库提取图片
    print("\n2. 使用本地库提取图片...")
    
    try:
        import fitz  # PyMuPDF
        
        # 打开PDF文件
        doc = fitz.open(pdf_file)
        print(f"成功打开PDF文件，共 {len(doc)} 页")
        
        # 提取图片
        image_count = 0
        images_data = {"images": []}
        
        for page_num in range(len(doc)):
            page = doc[page_num]
            images = page.get_images(full=True)
            
            for img in images:
                image_count += 1
                xref = img[0]
                base_image = doc.extract_image(xref)
                image_bytes = base_image["image"]
                image_ext = base_image["ext"]
                
                # 保存图片信息
                images_data["images"].append({
                    "page": page_num + 1,
                    "index": image_count,
                    "format": image_ext,
                    "size": len(image_bytes)
                })
                
                # 保存图片文件
                image_path = os.path.join(IMAGES_DIR, f"image_{image_count}.{image_ext}")
                with open(image_path, "wb") as f:
                    f.write(image_bytes)
                print(f"已保存图片: {image_path}")
        
        # 保存图片信息到文件
        with open(IMAGES_INFO_OUTPUT, "w", encoding="utf-8") as f:
            json.dump(images_data, f, ensure_ascii=False, indent=2)
        print(f"图片信息已保存到: {IMAGES_INFO_OUTPUT}")
        print(f"共提取了 {image_count} 张图片")
        
        doc.close()
        
    except Exception as e:
        print(f"图片提取过程中出错: {e}")
        import traceback
        traceback.print_exc()
    
    # 3. 将表格数据转换为CSV格式
    print("\n3. 将表格数据转换为CSV格式...")
    
    try:
        # 读取表格数据
        if os.path.exists(TABLES_JSON_OUTPUT):
            with open(TABLES_JSON_OUTPUT, "r", encoding="utf-8") as f:
                file_content = f.read()
            
            # 尝试解析JSON
            try:
                data = json.loads(file_content)
                
                # 处理不同格式的表格数据
                if isinstance(data, dict):
                    tables = data.get("tables", [])
                elif isinstance(data, list):
                    tables = data
                else:
                    tables = []
                
                print(f"找到 {len(tables)} 个表格")
                
                # 处理每个表格
                for i, table in enumerate(tables):
                    table_num = i + 1
                    
                    # 提取表格信息
                    if isinstance(table, dict):
                        page = table.get("page", "未知")
                        title = table.get("title", f"表格 {table_num}")
                        content = table.get("content", [])
                    else:
                        page = "未知"
                        title = f"表格 {table_num}"
                        content = table if isinstance(table, list) else []
                    
                    print(f"处理表格 {table_num} (第 {page} 页):")
                    print(f"表格标题: {title}")
                    print(f"表格行数: {len(content)}")
                    
                    # 保存为CSV文件
                    csv_filename = f"table_{table_num}.csv"
                    csv_path = os.path.join(TABLES_CSV_OUTPUT, csv_filename)
                    
                    with open(csv_path, "w", newline="", encoding="utf-8-sig") as f:
                        writer = csv.writer(f)
                        # 写入表头（如果有）
                        if content:
                            writer.writerows(content)
                    
                    print(f"表格已保存为: {csv_path}")
            except json.JSONDecodeError:
                print("警告：表格数据不是有效的JSON格式，跳过CSV转换")
                # 尝试直接保存原始内容
                csv_path = os.path.join(TABLES_CSV_OUTPUT, "table_raw.txt")
                with open(csv_path, "w", encoding="utf-8") as f:
                    f.write(file_content)
                print(f"原始表格数据已保存到: {csv_path}")
        else:
            print(f"表格文件不存在: {TABLES_JSON_OUTPUT}")
            
    except Exception as e:
        print(f"表格转换过程中出错: {e}")
        import traceback
        traceback.print_exc()
    
    print(f"\n=== 文件处理完成: {os.path.basename(pdf_file)} ===")
    print(f"文章摘要: {SUMMARY_OUTPUT}")
    print(f"表格数据 (JSON): {TABLES_JSON_OUTPUT}")
    print(f"表格数据 (CSV): {TABLES_CSV_OUTPUT}")
    print(f"图片信息: {IMAGES_INFO_OUTPUT}")
    print(f"图片文件: {IMAGES_DIR}/image_1.* 到 {IMAGES_DIR}/image_{image_count}.*")

print("\n=== 所有PDF文件处理完成 ===")
print(f"结果保存在: {OUTPUT_ROOT}")
